import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import {
  interpolatePopulationSurface, resolvePopulationSurface, validatePopulationSurfaceDataset,
  type AtlasReleaseManifest, type CoreSignalDataset, type PopulationSurfaceDataset, type TemporalEstimate,
} from '../src';

const root = resolve('apps/web/public/atlas/releases/atlas-mvp-2026-11-27-r17');
const read = <T,>(file: string): T => JSON.parse(readFileSync(resolve(root, file), 'utf8')) as T;
const manifest = read<AtlasReleaseManifest>('manifest.json');
const sourceId = 'hyde-3.5-gbc2025-baseline-population';

describe('core signals and explicit estimates', () => {
  it('preserves all 128 HYDE model snapshots and verifies every population total and output hash', () => {
    const snapshots = manifest.population_surfaces.snapshots.filter((item) => item.source_release_id === sourceId);
    expect(snapshots).toHaveLength(128);
    expect(snapshots[0].year).toBe(-9999);
    expect(snapshots.at(-1)?.year).toBe(2025);
    const masks = new Set<string>();
    for (const reference of snapshots) {
      const bytes = readFileSync(resolve(root, reference.data_file));
      expect(createHash('sha256').update(bytes).digest('hex')).toBe(manifest.artifacts[reference.data_file].sha256);
      const dataset = JSON.parse(bytes.toString()) as PopulationSurfaceDataset;
      expect(() => validatePopulationSurfaceDataset(dataset, reference)).not.toThrow();
      masks.add(dataset.transformation.native_valid_mask_sha256!);
      expect(dataset.transformation.political_allocation).toBe('none');
    }
    expect(masks.size).toBe(1);
    expect(snapshots.reduce((sum, item) => sum + item.covered_bin_count, 0)).toBe(2_280_064);
    expect(manifest.limitations).not.toContain('Pre-1960 historical population is a global estimate or source-disagreement range and is not spatially allocated.');
    expect(manifest.limitations.some((note) => note.includes('HYDE supplies modeled population grids from 10000 BCE'))).toBe(true);
  });

  it('interpolates compatible counts while preserving mass, missing coverage and endpoint lineage', () => {
    const selection = resolvePopulationSurface(manifest, sourceId, -9499, true)!;
    expect(selection.method).toBe('linear_counts');
    const [a, b] = selection.endpoints;
    const left = read<PopulationSurfaceDataset>(a.data_file);
    const right = read<PopulationSurfaceDataset>(b.data_file);
    const hashes: [string, string] = [manifest.artifacts[a.data_file].sha256, manifest.artifacts[b.data_file].sha256];
    const blended = interpolatePopulationSurface(selection, left, right, hashes);
    expect(blended.interpolation?.right_weight).toBe(0.5);
    expect(blended.transformation.source_total_people).toBe((a.source_total_people + b.source_total_people) / 2);
    expect(Math.abs(blended.transformation.floating_point_residual_people)).toBeLessThan(0.002);
    expect(blended.transformation.no_data_bin_count).toBe(left.transformation.no_data_bin_count);
    expect(blended.cells[100][2]).toBe((left.cells[100][2] + right.cells[100][2]) / 2);
    expect(left.interpolation).toBeUndefined();
    const wrongMask = structuredClone(right);
    wrongMask.transformation.native_valid_mask_sha256 = 'b'.repeat(64);
    expect(() => interpolatePopulationSurface(selection, left, wrongMask, hashes)).toThrow(/compatible/);
    const wrongCell = structuredClone(right);
    wrongCell.cells[0][0] += 1;
    expect(() => interpolatePopulationSurface(selection, left, wrongCell, hashes)).toThrow(/cell order/);
    expect(resolvePopulationSurface(manifest, sourceId, -9499, false)).toBeNull();
    expect(resolvePopulationSurface(manifest, sourceId, -10000, true)).toBeNull();
    expect(resolvePopulationSurface(manifest, sourceId, 2026, true)).toBeNull();
    expect(resolvePopulationSurface(manifest, 'ghsl-ghs-pop-r2023a', 2023, true)).toBeNull();
  });

  it('retains institutional identities and excludes incompatible or historical reference outlines', () => {
    for (const id of ['statutory_suffrage', 'religion_policy']) {
      const metric = manifest.metrics.find((item) => item.id === id)!;
      const data = read<CoreSignalDataset>(metric.data_file);
      expect(data.entities).toHaveLength(202);
      expect(data.observations).toHaveLength(28092);
      expect(data.observations.filter((item) => item.year < 2012).every((item) => item.display_code === null)).toBe(true);
      expect(data.observations.some((item) => item.code === 'VD20' && item.year === 2024 && item.display_code === 'USA')).toBe(true);
      expect(data.observations.filter((item) => ['VD128', 'VD138', 'VD130', 'VD139', 'VD156'].includes(item.code)).every((item) => item.display_code === null)).toBe(true);
      expect(data.observations.filter((item) => item.status === 'unknown').every((item) => item.value === null)).toBe(true);
      expect(metric.estimates_file).toBeUndefined();
      expect(metric.population_universe_id).toBeNull();
    }
  });

  it('preserves every core source value and the checksums of inherited observation files', () => {
    const previous = JSON.parse(readFileSync(resolve(root, '../atlas-mvp-2026-10-24-r16/manifest.json'), 'utf8')) as AtlasReleaseManifest;
    for (const filename of ['population.json', 'electricity.json', 'life-expectancy.json', 'gdp-per-capita.json',
      'economics/wdi-si-pov-gini.json', 'economics/wdi-si-pov-dday.json', 'institutions/vdem16-v2x_suffr.json', 'institutions/vdem16-v2csrlgrep_ord.json']) {
      expect(manifest.artifacts[filename]).toEqual(previous.artifacts[filename]);
    }
    for (const metric of manifest.metrics.filter((item) => item.data_file.startsWith('core-signals/'))) {
      const dataset = read<CoreSignalDataset & { source_dataset_file: string }>(metric.data_file);
      const source = read<{ observations: Array<[string, number, number, number]> }>(dataset.source_dataset_file);
      const institutional = dataset.source_dataset_file.startsWith('institutions/');
      const originals = new Map(source.observations.map(([code, year, value]) => [`${institutional ? 'VD' : ''}${code}:${year}`, value]));
      for (const item of dataset.observations) {
        expect(item.value).toBe(originals.get(`${item.code}:${item.year}`) ?? null);
      }
    }
  });

  it('adds only the two eligible scalar estimates with reproducible endpoints, leaving surveys source-only', () => {
    const data = read<{ estimates: TemporalEstimate[] }>('core-signals/access_to_electricity-estimates.json');
    expect(data.estimates.map((item) => [item.code, item.year])).toEqual([['UGA', 1992], ['UGA', 1993]]);
    for (const estimate of data.estimates) {
      const [left, right] = estimate.lineage.endpoints;
      const w = estimate.lineage.parameters.right_weight;
      expect(estimate.value).toBe(left.value * (1 - w) + right.value * w);
      expect(estimate.lineage.source_artifact_sha256).toMatch(/^[a-f0-9]{64}$/);
    }
    for (const id of ['poverty_headcount_3usd', 'welfare_gini']) {
      const metric = manifest.metrics.find((item) => item.id === id)!;
      expect(metric.estimates_file).toBeUndefined();
      const dataset = read<CoreSignalDataset>(metric.data_file);
      expect(dataset.observations).toHaveLength(2434);
      expect(dataset.observations.every((item) => item.value !== null && item.value >= 0 && item.value <= 100)).toBe(true);
    }
  });
});
