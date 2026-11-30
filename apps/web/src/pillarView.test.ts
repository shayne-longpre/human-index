import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { expect, it } from 'vitest';
import {
  comparisonYear,
  selectConditions,
  validateAtlasReleaseManifest,
  validateConditionDataset,
  type AtlasReleaseManifest,
  type ConditionDataset,
} from '@atlas/contracts';
import { pillarView } from './pillarView';
import { metricColor } from './metricViews';

const dir = new URL(
  '../public/atlas/releases/atlas-mvp-2026-11-29-r23/',
  import.meta.url,
);
const manifest: AtlasReleaseManifest = JSON.parse(
  readFileSync(new URL('manifest.json', dir), 'utf8'),
);
const tree = manifest.pillar_index!;
function load(metric: string) {
  const file = manifest.metrics.find((m) => m.id === metric)!.data_file;
  const data: ConditionDataset = JSON.parse(
    gunzipSync(readFileSync(new URL(file, dir))).toString(),
  );
  return { data, file, sha: manifest.artifacts[file].sha256 };
}
const { data, file, sha } = load(tree.root);
const view = (year: number, from: number | null) =>
  pillarView(
    data,
    selectConditions(data, year),
    year,
    from,
    '',
    file,
    sha,
    2012,
  );

it('validates every published branch, source and indicator with one parent', () => {
  validateAtlasReleaseManifest(manifest);
  expect(tree.nodes).toHaveLength(15);
  expect(manifest.research_hierarchy?.domains.map((d) => d.id)).toEqual([
    'rights',
    'material',
    'quality',
    'context',
  ]);
  for (const n of tree.nodes) validateConditionDataset(load(n.metric_id).data);
});
it('reproduces the Iraq decline and recovery with exact endpoint contributions', () => {
  const iraq = (year: number, from: number | null) =>
    view(year, from).dataset.observations.find((r) => r.support_id === 'IRQ')!;
  expect(iraq(2012, null).value).toBeCloseTo(71.43577035, 7);
  expect(iraq(2014, null).value).toBeCloseTo(64.21927375, 7);
  expect(iraq(2018, null).value).toBeCloseTo(71.06850618, 7);
  const change = iraq(2014, 2012);
  expect(change.value).toBeCloseTo(-7.2164966, 7);
  expect(
    Object.values(
      change.attributes.child_contributions as Record<string, number>,
    ).reduce((a, b) => a + b, 0),
  ).toBeCloseTo(change.value!, 9);
  expect(change.derivation?.input_ids).toEqual([
    'index:progress:IRQ:2012',
    'index:progress:IRQ:2014',
  ]);
  const comparison = view(2014, 2012);
  expect(
    comparison.dataset.observations.find((r) => r.support_id === 'ABW')!.value,
  ).toBeNull();
  expect(comparison.summary.cohort_territories).toBe(130);
  expect(comparisonYear([2012, 2013], 2012, 2013)).toBeNull();
  expect(metricColor(tree.root, -5, [-100, 100])).not.toEqual(
    metricColor(tree.root, 5, [-100, 100]),
  );
});
it('retains actual BCE scopes and source uncertainty without generating ancient scores', () => {
  const old = view(-9999, null);
  expect(old.summary.mean).toBeNull();
  expect(
    old.dataset.observations.every(
      (r) => r.value === null && r.attributes.native_sha256,
    ),
  ).toBe(true);
  expect(
    old.dataset.observations.some(
      (r) =>
        r.category?.includes('20 to under 30 years') &&
        r.temporal_basis === 'period_summary',
    ),
  ).toBe(true);
  expect(
    old.dataset.observations.some((r) => r.attributes.source_inferred === true),
  ).toBe(true);
  expect(
    view(-408, null).dataset.observations.some(
      (r) => r.attributes.native_id === 'decree:IG-I3-104',
    ),
  ).toBe(true);
  expect(
    view(-410, null).dataset.observations.some(
      (r) => r.attributes.native_id === 'decree:IG-I3-104',
    ),
  ).toBe(false);
});

it('shows documented CE evidence before territorial scoring begins', () => {
  const historical = view(1850, null);
  expect(historical.summary.mean).toBeNull();
  expect(
    historical.dataset.observations.some(
      (r) =>
        r.attributes.native_metric === 'condition:registered_deaths_sweden',
    ),
  ).toBe(true);
  expect(
    view(2023, null).dataset.observations.every(
      (r) => !r.attributes.historical_pillar,
    ),
  ).toBe(true);
});
