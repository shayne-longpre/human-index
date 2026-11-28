import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { validateAtlasReleaseManifest, validateHistoricalResearchClaim, validateResearchHierarchy, validateInstitutionalEvidenceDataset,
  type AtlasReleaseManifest, type HistoricalResearchClaim, type LifeExpectancyDataset } from '../src';

const root = resolve('apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r18');
const read = <T,>(path: string): T => JSON.parse(readFileSync(resolve(root, path), 'utf8')) as T;
const manifest = read<AtlasReleaseManifest>('manifest.json');

describe('historical taxonomy release', () => {
  it('retains source observations and population accounting under the lower life-expectancy bands', () => {
    const original = read<LifeExpectancyDataset>('life-expectancy.json');
    const metric = manifest.metrics.find((item) => item.id === 'life_expectancy_at_birth')!;
    const updated = read<LifeExpectancyDataset>(metric.data_file);
    expect(updated.observations).toEqual(original.observations);
    expect(updated.years).toEqual(original.years);
    expect(metric.display_scale.bins?.slice(0, 5)).toEqual([0, 20, 30, 40, 50]);
    for (const [index, summary] of updated.summaries.entries()) {
      expect(summary.population).toBe(original.summaries[index].population);
      expect(summary.unknown_condition_population).toBe(original.summaries[index].unknown_condition_population);
      expect(summary.bins.reduce((total, bin) => total + bin.population, 0) + summary.unknown_condition_population).toBe(summary.population);
    }
  });

  it('publishes three new source-coded rights tables without replacing inherited evidence', () => {
    expect(() => validateAtlasReleaseManifest(manifest)).not.toThrow();
    const prior = read<AtlasReleaseManifest>('../atlas-mvp-2026-11-27-r17/manifest.json');
    for (const [name, record] of Object.entries(prior.artifacts)) expect(manifest.artifacts[name]).toEqual(record);
    const added = manifest.institutional_evidence!.datasets.filter((item) => !prior.institutional_evidence!.datasets.some((old) => old.id === item.id));
    expect(added).toHaveLength(3);
    expect(added.reduce((total, item) => total + item.known_value_count, 0)).toBe(76682);
    for (const item of added) {
      const bytes = readFileSync(resolve(root, item.data_file));
      expect(createHash('sha256').update(bytes).digest('hex')).toBe(manifest.artifacts[item.data_file].sha256);
      const data = JSON.parse(bytes.toString());
      expect(() => validateInstitutionalEvidenceDataset(data, item)).not.toThrow();
      expect(data.source_rows).toHaveLength(28092);
      expect(data.observations.every((row: [string, number, number, number]) => row[1] >= 1789 && row[1] <= 2025 && Number.isInteger(row[2]) && row[2] >= 0 && row[2] <= 4)).toBe(true);
      expect(data.source_rows.length).toBeGreaterThan(data.observations.length);
    }
  });

  it('requires scoped historical claims and rejects duplicate parents or invented category codes', () => {
    const hierarchy = manifest.research_hierarchy!;
    expect(() => validateResearchHierarchy(hierarchy)).not.toThrow();
    const duplicate = structuredClone(hierarchy);
    duplicate.domains[1].subdomains[0].indicators.push(duplicate.domains[0].subdomains[0].indicators[0]);
    expect(() => validateResearchHierarchy(duplicate)).toThrow(/Duplicate/);
    // Explicit synthetic test-only claim; no historical assertion is published.
    const claim: HistoricalResearchClaim = {
      id: 'synthetic-test-claim', metric_id: 'participatory_body',
      scope: { support_system: 'site', support_id: 'synthetic-test-site', start_year: -10, end_year_exclusive: 10, temporal_basis: 'documented_valid_interval' },
      subject: { group: 'synthetic eligible group', aspect: 'institutional_form', scope_note: 'Synthetic fixture only' },
      value: { kind: 'category_set', vocabulary_id: 'participatory_body', possible_codes: ['community_assembly', 'status_council'], semantics: 'documented_possibilities' },
      provenance: { kind: 'source_reported', source_release_id: 'synthetic-test', original_record_locator: 'test-row', record_artifact_sha256: 'a'.repeat(64) },
    };
    expect(() => validateHistoricalResearchClaim(claim, hierarchy)).not.toThrow();
    const unknown = structuredClone(claim);
    if (unknown.value.kind === 'category_set') unknown.value.possible_codes = ['unknown'];
    expect(() => validateHistoricalResearchClaim(unknown, hierarchy)).toThrow(/Unknown historical category/);
    expect(() => validateHistoricalResearchClaim({ ...claim, subject: { ...claim.subject, group: '' } }, hierarchy)).toThrow(/group/);
    expect(hierarchy.index_design.status).toBe('not_computed');
  });
});
