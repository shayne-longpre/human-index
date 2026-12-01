import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { expect, it } from 'vitest';
import {
  comparePillarWeights,
  partialScoreRange,
  validateAtlasReleaseManifest,
  type AtlasReleaseManifest,
  type ConditionDataset,
} from '@atlas/contracts';
import { pillarView } from './pillarView';
import { rangeColor, rangeWidths } from './scoreMap';

const dir = new URL('../public/atlas/releases/atlas-mvp-2026-12-01-r27/', import.meta.url);
const manifest: AtlasReleaseManifest = JSON.parse(readFileSync(new URL('manifest.json', dir), 'utf8'));
const read = (slug: string): ConditionDataset =>
  JSON.parse(gunzipSync(readFileSync(new URL('pillars/' + slug + '.json.gzip', dir))).toString());
const root = read('index_progress');
const at = (year: number, from: number | null, estimates = true) =>
  pillarView(
    root,
    root.observations.filter((r) => r.start_year === year),
    year,
    from,
    '',
    'file',
    'hash',
    2012,
    estimates,
  );

it('maps bounded evidence without adding a point to a mean and recomputes bounds with estimates off', () => {
  const v = at(2023, null);
  expect([v.summary.known, v.summary.partial, v.summary.records]).toEqual([45, 172, 217]);
  const uk = v.dataset.observations.find((r) => r.support_id === 'GBR')!;
  expect(uk.value).toBeNull();
  const [lo, hi] = partialScoreRange(uk)!;
  expect(hi - lo).toBeCloseTo(100 / 9);
  expect(rangeColor(uk)).toEqual(rangeWidths.find((b) => b.minimum === 0)!.color);
  for (const width of [25, 50]) {
    expect(rangeColor({ ...uk, attributes: { missing_weight_bounds: [3, 3 + width] } })).toEqual(
      rangeWidths.find((b) => b.minimum === width)!.color,
    );
  }
  const mx = at(2023, null, false).dataset.observations.find((r) => r.support_id === 'MEX')!;
  expect(partialScoreRange(mx)![1] - partialScoreRange(mx)![0]).toBeCloseTo(100 / 9);
  expect(partialScoreRange({ ...uk, attributes: { missing_weight_bounds: [0, 100] } })).toBeUndefined();
});
it('matches scenario changes independently to both endpoint levels and rejects noncomparable pairs', () => {
  const changes = at(2023, 2022);
  const row = changes.dataset.observations.find((r) => r.support_id === 'EST')!;
  const sensitivity = row.attributes.weight_sensitivity as ReturnType<typeof comparePillarWeights>;
  expect(changes.summary.flips).toBe(1);
  expect(sensitivity?.flips).toBe(true);
  expect(sensitivity!.changes.material).toBeCloseTo(-0.024123, 6);
  expect(sensitivity!.changes.rights).toBeCloseTo(0.018348, 6);
  expect(sensitivity!.changes.quality).toBeCloseTo(0.079167, 6);
  const children = (y: number) =>
    root.observations.find((r) => r.support_id === 'EST' && r.start_year === y)!.attributes
      .child_levels as Record<string, number>;
  const a = children(2022),
    b = children(2023);
  for (const priority of ['rights', 'material', 'quality'] as const) {
    const weighted = (end: typeof a) =>
      Object.entries(end).reduce(
        (s, [k, v]) => s + v * (k === 'condition:index_' + priority ? 0.5 : 0.25),
        0,
      );
    expect(sensitivity!.changes[priority]).toBeCloseTo(weighted(b) - weighted(a), 10);
  }
  const broken = at(2023, 2012).dataset.observations.find((r) => r.support_id === 'ARM')!;
  expect(broken.attributes.comparison_issue).toBeTruthy();
  expect(broken.attributes.weight_sensitivity).toBeUndefined();
  expect(partialScoreRange(broken)).toBeUndefined();
});
it('preserves the participation branch weight, both source ordinals, and descriptive historical tiers', () => {
  validateAtlasReleaseManifest(manifest);
  const env = read('index_civic'),
    consult = read('index_consultation'),
    branch = read('index_effective_voice');
  const levels = new Map(consult.observations.map((r) => [r.support_id + ':' + r.start_year, r.value]));
  const scores = new Map(branch.observations.map((r) => [r.support_id + ':' + r.start_year, r.value]));
  for (const r of env.observations.filter((r) => r.start_year >= 2012)) {
    const id = r.support_id + ':' + r.start_year,
      v = levels.get(id);
    const expected = v == null || r.value == null ? null : (v + r.value) / 2;
    expect(scores.get(id)).toEqual(expected);
  }
  expect(
    manifest.pillar_index!.nodes.find((n) => n.metric_id === 'condition:index_rights')!.children,
  ).toHaveLength(5);
  const tier = read('settlement_tiers');
  const sample = tier.observations.filter(
    (r) => r.start_year <= -2999 && r.end_year_exclusive > -2999 && r.status === 'known',
  );
  expect(sample.find((r) => r.support_id === 'IqUruk*')?.value).toBe(4);
  expect(sample.find((r) => r.support_id === 'JpJomo4')?.value).toBe(2);
  expect(sample.find((r) => r.support_id === 'IqUruk*')?.temporal_basis).toBe('period_summary');
  expect(
    root.observations
      .filter((r) => r.attributes.native_metric === 'condition:settlement_tiers')
      .every((r) => r.value === null),
  ).toBe(true);
});
