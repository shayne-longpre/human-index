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
