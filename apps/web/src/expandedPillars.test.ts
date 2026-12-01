import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { expect, it } from 'vitest';
import {
  pairedChange,
  validateAtlasReleaseManifest,
  validateConditionDataset,
  type AtlasReleaseManifest,
  type ConditionDataset,
} from '@atlas/contracts';
import { indexLedger } from './indexLedger';

const root = new URL('../public/atlas/releases/atlas-mvp-2026-11-29-r25/', import.meta.url);
const manifest: AtlasReleaseManifest = JSON.parse(readFileSync(new URL('manifest.json', root), 'utf8'));
function load(slug: string): ConditionDataset {
  const file = manifest.condition_evidence!.find((r) => r.metric_id === 'condition:' + slug)!.data_file;
  return JSON.parse(gunzipSync(readFileSync(new URL(file, root))).toString());
}
it('reconciles paired source codes by territory and year and exposes each underlying observation', () => {
  validateAtlasReleaseManifest(manifest);
  const ledger = indexLedger(manifest.pillar_index!);
  expect(ledger.signals.size).toBe(15);
  for (const [key, indicator] of [
    ['justice', 'access_to_justice'],
    ['servitude', 'freedom_from_servitude'],
  ]) {
    const signal = ledger.signals.get(indicator)!;
    expect(signal.levels).toHaveLength(9);
    const t = signal.node.taxonomy!;
    if (t.kind !== 'signal') throw new Error('Missing signal');
    const native = new Map(
      t.inputs.flatMap((input) => {
        const d: ConditionDataset = JSON.parse(
          gunzipSync(readFileSync(new URL(input.file, root))).toString(),
        );
        return d.observations.map((o) => [input.file + '::' + o.id, o] as const);
      }),
    );
    const data = load('index_' + key);
    validateConditionDataset(data);
    for (const row of data.observations.filter((o) => !o.attributes.historical_pillar && o.value !== null)) {
      const [a, b] = row.derivation!.input_ids.map((id) => native.get(id)!);
      if (
        !a ||
        !b ||
        a.support_id !== b.support_id ||
        a.start_year !== row.start_year ||
        b.start_year !== row.start_year ||
        row.value !== 12.5 * (a.value! + b.value!)
      )
        throw new Error('Incorrect paired score ' + row.id);
    }
  }
});
it('preserves survey ambiguity and withholds changes across different welfare definitions or PIP spells', () => {
  for (const slug of ['index_poverty', 'index_material', 'index_progress']) {
    const d = load(slug);
    const row = (code: string, year: number) =>
      d.observations.find((r) => r.support_id === code && r.start_year === year)!;
    expect(row('GBR', 2023).value).toBeNull();
    expect(row('GBR', 2023).attributes.missing_inputs).toContain('Poverty depth at $3 a day');
    expect(d.observations.some((r) => r.value === null && r.attributes.poverty_issue)).toBe(true);
    const diff = (code: string) => pairedChange(row(code, 2023), row(code, 2012), 2012, 'test', 'test');
    expect(diff('ARM').value).toBeNull();
    expect(diff('ARM').attributes.comparison_issue).toBeTruthy();
    expect(diff('BRA').value).toBeCloseTo(row('BRA', 2023).value! - row('BRA', 2012).value!);
  }
});
it('publishes native education years and distinguishes scored coverage from historical context', () => {
  for (const slug of ['schooling_years', 'adult_literacy']) validateConditionDataset(load(slug));
  const tree = manifest.pillar_index!;
  for (const node of tree.nodes) {
    const data = load(node.metric_id.split(':')[1]);
    const rows = data.observations.filter((r) => !r.attributes.historical_pillar);
    expect(node.score_coverage).toEqual({
      total: rows.length,
      known: rows.filter((r) => r.value !== null).length,
      fixed_cohort: new Set(rows.filter((r) => r.attributes.fixed_cohort).map((r) => r.support_id)).size,
    });
  }
  expect(tree.nodes.find((n) => n.metric_id === tree.root)!.score_coverage?.fixed_cohort).toBe(28);
});

it('reproduces every r26 poverty bridge and preserves the survey-only territorial frame on both change endpoints', async () => {
  const { pillarView } = await import('./pillarView');
  const dir = new URL('../public/atlas/releases/atlas-mvp-2026-11-30-r26/', import.meta.url);
  const release: AtlasReleaseManifest = JSON.parse(readFileSync(new URL('manifest.json', dir), 'utf8'));
  validateAtlasReleaseManifest(release);
  function series(key: string): ConditionDataset {
    return JSON.parse(
      gunzipSync(readFileSync(new URL('pillars/index_' + key + '.json.gzip', dir))).toString(),
    );
  }
  const poverty = series('poverty');
  const bridges = poverty.observations.filter((r) => r.attributes.poverty_method === 'interpolated');
  expect(bridges).toHaveLength(170);
  const inputFile = 'economics/pip-poverty-gap-2021-ppp.json';
  const native = JSON.parse(readFileSync(new URL(inputFile, dir), 'utf8'));
  const records = new Map<string, [string, number, number, number]>(
    native.observations.map((r: [string, number, number, number]) => [r[0], r]),
  );
  for (const row of bridges) {
    const raw = row.attributes.source_measure as {
      value: number;
      upper_weight: number;
      endpoints: {
        year: number;
        locator: string;
        value: number;
        welfare_type: string;
        comparable_spell: string;
      }[];
    };
    const [a, b] = raw.endpoints;
    if (
      !(
        a.year < row.start_year &&
        row.start_year < b.year &&
        b.year - a.year <= 5 &&
        a.comparable_spell &&
        a.comparable_spell === b.comparable_spell &&
        a.welfare_type === b.welfare_type
      )
    )
      throw new Error(row.id + ': invalid survey endpoints');
    for (const end of raw.endpoints) {
      expect(records.get(end.locator)?.slice(1, 3)).toEqual([end.year, end.value]);
      expect(row.derivation!.input_ids).toContain(inputFile + '::' + end.locator);
    }
    expect(raw.upper_weight).toBe((row.start_year - a.year) / (b.year - a.year));
    expect(raw.value).toBeCloseTo(a.value + raw.upper_weight * (b.value - a.value), 12);
    expect(row.value).toBeCloseTo(100 * (1 - raw.value), 10);
  }
  const d = series('progress');
  const rows = d.observations.filter((r) => r.start_year === 2023);
  const view = (from: number | null, estimates: boolean) =>
    pillarView(d, rows, 2023, from, '', 'file', 'hash', 2012, estimates);
  expect(view(null, true).summary.known).toBe(45);
  const surveyOnly = view(null, false);
  expect(surveyOnly.summary.known).toBe(42);
  expect(surveyOnly.summary.reference_residents).toBe(view(null, true).summary.reference_residents);
  expect(surveyOnly.summary.cohort_territories).toBeLessThan(view(null, true).summary.cohort_territories);
  const mexico = (from: number) =>
    view(from, false).dataset.observations.find((r) => r.support_id === 'MEX')!;
  expect(mexico(2021).attributes.from_value).toBeNull();
  expect(mexico(2022).attributes.from_value).toBeTypeOf('number');
  expect(mexico(2022).value).toBeNull();
});
