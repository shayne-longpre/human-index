import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';
import axe from 'axe-core';
const release='atlas-mvp-2026-11-28-r20';

test('r20 shows one ledger, resolved integrations and actionable remaining issues',async({page},info)=>{
  const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(`/?page=sources&release=${release}`);
  await expect(page.getByRole('table')).toHaveCount(1);
  await expect(page.locator('.ledger-tally strong')).toHaveText('45 / 72');
  await page.screenshot({path:info.outputPath('r20-sources-overview.png'),fullPage:true});
  await page.getByLabel('Find a measure or source').fill('life expectancy');
  await page.getByRole('button',{name:'Life expectancy at birth',exact:true}).click();
  await expect(page.locator('.ledger-indicator')).toContainText('4 / 4');
  await expect(page.locator('.ledger-source').filter({hasText:'Clio Infra'})).toContainText('CC0 1.0');
  await page.getByLabel('Find a measure or source').fill('Assembly or council');
  await page.getByRole('button',{name:'Assembly or council form',exact:true}).click();
  await expect(page.locator('.ledger-source')).toContainText('executive constraints are published');
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:info.outputPath('r20-sources-mobile.png'),fullPage:true});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true);
  await page.addScriptTag({content:axe.source});
  const violations=await page.evaluate(async()=>{
    const result=await (window as typeof window & {axe:{run:(root:Document)=>Promise<{violations:Array<{id:string;impact:string|null}>}>}}).axe.run(document);
    return result.violations.filter(v=>v.impact==='serious'||v.impact==='critical');
  });
  expect(violations).toEqual([]);expect(errors).toEqual([]);
});

test('resolved Nok date and HMD attribution are inspectable in Atlas',async({page})=>{
  await page.goto(`/?metric=condition:seshat_court&year=0&release=${release}&borders=0`);
  await page.getByLabel('Find a place or evidence state').fill('Nok');
  await expect(page.locator('.condition-table')).toContainText('900 BCE–c. era boundary (1 BCE–1 CE)');
  await page.goto(`/?metric=condition:historical_life&year=1859&release=${release}&borders=0`);
  await page.getByLabel('Find a place or evidence state').fill('France');
  await page.getByRole('button',{name:'France',exact:true}).click();
  await page.getByText('Original fields and derivation',{exact:true}).click();
  await expect(page.locator('.evidence-detail')).toContainText('Human Mortality Database');
  await expect(page.locator('.evidence-detail')).toContainText('numeric discrepancy retained');
  await expect(page.locator('.evidence-detail')).toContainText('35.33');
});

test('urban grids load one source year and export that exact shard',async({page},info)=>{
  test.setTimeout(60_000);
  const requests:string[]=[];const errors:string[]=[];
  page.on('request',r=>{if(r.url().includes('hyde-urban-')&&r.url().endsWith('.json.gzip')) requests.push(r.url());});
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(`/?metric=condition:hyde_urban&year=2020&release=${release}&borders=0`);
  await expect(page.locator('.condition-panel h2')).toContainText('17,813 known records');
  await expect(page.getByRole('link', {name:'Download source series · CSV.gz'})).toHaveAttribute('href', /hyde-urban-2020\.csv\.gzip$/);
  expect(requests).toHaveLength(1);expect(requests[0]).toContain('hyde-urban-2020.json.gzip');
  await page.locator('.atlas-stage').screenshot({path:info.outputPath('r20-urban-map.png')});
  const pending=page.waitForEvent('download');await page.getByRole('button',{name:'Download this exact view · JSON'}).click();
  const bundle=JSON.parse(await readFile((await(await pending).path())!,'utf8'));
  expect(bundle.condition_evidence.artifact_file).toBe('conditions/r20/hyde-urban-2020.json.gzip');
  expect(bundle.condition_evidence.observations).toHaveLength(17813);
  expect(bundle.condition_evidence.observations.every((r:{start_year:number,evidence_kind:string})=>r.start_year===2020&&r.evidence_kind==='source_model')).toBe(true);
  expect(bundle.condition_evidence.artifact_sha256).toBe(bundle.provenance.release_manifest.artifacts[bundle.condition_evidence.artifact_file].sha256);
  await page.getByLabel('Measure',{exact:true}).selectOption('condition:child_mortality');
  await expect(page.locator('.condition-panel')).toContainText('Live-birth cohort');
  await page.getByLabel('Measure',{exact:true}).selectOption('condition:clio_recruitment');
  await expect(page.locator('.condition-category-key')).toContainText('Competitive election');
  expect(errors).toEqual([]);
});
