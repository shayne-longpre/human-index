import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';
import { describe, expect, it } from 'vitest';
import { selectConditions, validateConditionDataset, validateResearchHierarchy, type ConditionDataset, type AtlasReleaseManifest } from '../src';
const root = new URL('../../../apps/web/public/atlas/releases/atlas-mvp-2026-11-28-r19/', import.meta.url);
const manifest: AtlasReleaseManifest = JSON.parse(readFileSync(new URL('manifest.json', root), 'utf8'));
function dataset(slug: string): ConditionDataset { return JSON.parse(gunzipSync(readFileSync(new URL(`conditions/${slug}.json.gzip`,root))).toString()); }
describe('published historical conditions', () => {
  it('verifies every added compressed artifact and validates all 23 datasets', () => {
    expect(manifest.condition_evidence).toHaveLength(23);
    for (const c of manifest.condition_evidence!) {
      for (const file of [c.data_file,c.download_file]) {
        const bytes=readFileSync(new URL(file,root));
        expect(bytes.length).toBe(manifest.artifacts[file].bytes);
        expect(createHash('sha256').update(bytes).digest('hex')).toBe(manifest.artifacts[file].sha256);
      }
      const d=dataset(c.metric_id.slice(10));
      validateConditionDataset(d);
      expect(d.observations.filter(r=>r.status==='known')).toHaveLength(c.coverage.known_values);
    }
    validateResearchHierarchy(manifest.research_hierarchy!);
  });
  it('preserves ancient sample scope, assumptions, overlaps and reported bounds without annualization', () => {
    const d=dataset('historical_life');
    const ancient=selectConditions(d,-9999);
    expect(ancient).toHaveLength(1);
    expect(ancient[0]).toMatchObject({value:24.6,temporal_basis:'period_summary',evidence_kind:'source_model',attributes:{sample_skeletons:217}});
    expect(selectConditions(d,-8299)).toHaveLength(2); // inclusive source periods overlap; no forced choice/mean
    expect(selectConditions(d,-4999)).toHaveLength(0);
    expect(selectConditions(d,-1999)[0]).toMatchObject({value:null,lower:25,upper:28,status:'known',temporal_basis:'approximate_date'});
    expect(d.observations.filter(r=>r.attributes.attribution_match===false)).toHaveLength(10);
  });
  it('treats archaeological windows as display selection, retaining source dates, specimens and missing coordinates', () => {
    const d=dataset('skeletal_stature'); const selected=selectConditions(d,-9999);
    expect(selected).toHaveLength(6);
    expect(selected.every(r=>r.temporal_basis==='approximate_date' && Math.abs(r.start_year+9999)<=500)).toBe(true);
    expect(d.supports.some(s=>s.point===null)).toBe(true);
    expect(d.observations.every(r=>r.evidence_kind!=='atlas_inference')).toBe(true);
  });
  it('retains source-inferred absence, unknown and disputed institutional states without a rights score', () => {
    const d=dataset('seshat_formal_legal_code');
    const ancient=selectConditions(d,-9999);
    expect(ancient.some(r=>r.category==='A' && r.temporal_basis==='period_summary' && r.value===null)).toBe(true);
    expect(d.observations.some(r=>r.category==='IA' && r.evidence_kind==='source_inference')).toBe(true);
    expect(d.observations.some(r=>r.status==='uncoded')).toBe(true);
    expect(d.observations.filter(r=>r.temporal_basis==='period_summary').every(r=>r.derivation?.input_ids.length===2)).toBe(true);
    expect(selectConditions(dataset('v2clslavem_ord'),-9999)).toHaveLength(0);
  });
  it('does not convert a reporting floor into zero or an exact prevalence', () => {
    const d=dataset('undernourishment');
    const bounds=d.observations.filter(r=>r.evidence_kind==='atlas_inference');
    expect(bounds).toHaveLength(1221);
    expect(bounds.every(r=>r.value===null && r.lower===0 && r.upper===2.5 && r.attributes.source_reported_value===2.5)).toBe(true);
    const broken = structuredClone(d);
    const derived = broken.observations.find(r => r.evidence_kind === 'atlas_inference')!;
    delete derived.derivation;
    for (const kind of ['atlas_inference', 'atlas_calculation'] as const) {
      derived.evidence_kind = kind;
      expect(() => validateConditionDataset(broken)).toThrow('Derived evidence requires lineage');
    }
  });
  it('keeps published child growth intervals, sex strata and source gaps', () => {
    const d=dataset('child_stunting');
    expect(d.coverage.known_values).toBe(4050);
    expect(d.observations[0].attributes).toHaveProperty('male');
    expect(d.observations.filter(r=>r.status==='unknown')).toHaveLength(1000);
    expect(selectConditions(d,1999)).toHaveLength(0);
  });
});
