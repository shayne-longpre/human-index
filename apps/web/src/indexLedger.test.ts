import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { expect, it } from 'vitest';
import { validateAtlasReleaseManifest, type AtlasReleaseManifest } from '@atlas/contracts';
import { indexLedger, rawBand } from './indexLedger';

const dir = new URL('../public/atlas/releases/atlas-mvp-2026-11-29-r24/', import.meta.url);
const manifest: AtlasReleaseManifest = JSON.parse(readFileSync(new URL('manifest.json', dir), 'utf8'));
const index = manifest.pillar_index!,
  ledger = indexLedger(index);

it('derives paths, weights and discrete outputs from the release used by the map', () => {
  validateAtlasReleaseManifest(manifest);
  expect(ledger.signals.size).toBe(9);
  expect(ledger.signals.get('stunting')!.path).toEqual([
    'Human Progress',
    'Quality of life',
    'Health & nutrition',
    'Child stunting',
  ]);
  expect(ledger.signals.get('stunting')!.weight).toBeCloseTo(1 / 12);
  expect(ledger.rows.get('condition:index_rights')!.levels).toHaveLength(13);
  expect(ledger.root.levels).toBeNull();
  expect(ledger.root.children[1].node.label).toBe('Economics & Material Resources');
});
it('retains the exact raw files, anchors and ordinal labels used by each scored signal', () => {
  const panel = JSON.parse(
    gunzipSync(readFileSync(new URL(manifest.progress_pilot!.data_file, dir))).toString(),
  );
  for (const entry of ledger.signals.values()) {
    const t = entry.node.taxonomy!;
    if (t.kind !== 'signal') throw new Error('Missing input scale');
    const key = entry.node.metric_id.replace('condition:index_', '');
    expect(t.inputs[0].file).toBe(panel.files[key]);
    expect([t.unit, t.zero, t.hundred, t.transform]).toEqual(panel.measures[key].slice(1));
    if (t.categories) {
      const r = manifest.condition_evidence!.find((r) => r.data_file === t.inputs[0].file);
      expect(t.categories).toEqual(r?.category_labels);
    }
  }
  expect(ledger.signals.get('organized_violence_country_year')!.node.taxonomy).toMatchObject({
    inputs: [{ file: 'conflict/ucdp-cy-26.1.json' }, { file: 'population.json' }],
  });
});
it('renders score bands in original units with correct inclusivity and transforms', () => {
  const bands = (id: string) => {
    const t = ledger.signals.get(id)!.node.taxonomy!;
    if (t.kind !== 'signal') throw new Error('No raw scale');
    return index.display_bands!.map((_, i) => rawBand(t, index.display_bands!, i));
  };
  expect(bands('stunting')).toEqual(['over 45', 'over 30 to 45', 'over 15 to 30', '15 or less']);
  expect(bands('electricity')).toEqual(['under 25', '25 to under 50', '50 to under 75', '75 or more']);
  expect(bands('gdp_per_person')[1]).toContain('2,738.61');
  expect(bands('organized_violence_country_year')[3]).toBe('2.17 or less');
});
