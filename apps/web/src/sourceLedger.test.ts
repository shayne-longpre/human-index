import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';
import type { AtlasReleaseManifest } from '@atlas/contracts';
import { ledgerProgress, productInRelease, type LedgerIndicator } from './sourceLedger';
const manifest: AtlasReleaseManifest = JSON.parse(readFileSync(new URL('../public/atlas/releases/atlas-mvp-2026-11-28-r19/manifest.json',import.meta.url),'utf8'));
it('does not mark missing variables delivered because their provider is acquired or published', () => {
  expect(productInRelease({source_id:'vdem',metric_ids:['condition:nonexistent'],dataset_ids:[],release_ids:[],role:''},manifest)).toBe(false);
  expect(productInRelease({source_id:'hyde',metric_ids:[],dataset_ids:[],release_ids:[],role:''},manifest)).toBe(false);
  const leaves=manifest.research_hierarchy!.domains.flatMap(d=>d.subdomains.flatMap(s=>s.indicators)) as LedgerIndicator[];
  expect(ledgerProgress(leaves.find(i=>i.id==='stunting')!,manifest).complete).toBe(true);
  expect(ledgerProgress(leaves.find(i=>i.id==='freedom_from_servitude')!,manifest).complete).toBe(false); // Seshat still outstanding
  expect(ledgerProgress(leaves.find(i=>i.id==='water')!,manifest).complete).toBe(false);
  const everyBoundMetric=leaves.flatMap(i=>(i.products??[]).flatMap(p=>p.metric_ids));
  expect(manifest.condition_evidence!.every(c=>everyBoundMetric.includes(c.metric_id))).toBe(true);
});
