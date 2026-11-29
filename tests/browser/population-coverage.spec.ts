import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';
const release = 'atlas-mvp-2026-11-28-r22';
const pilot = (year: number) => `/?metric=condition:progress_pilot&year=${year}&release=${release}`;
test('historical cases expose assumptions, frames, map legend and exact export', async ({
  page,
}, info) => {
  await page.goto(pilot(-6599));
  const evidence = page.getByRole('region', { name: 'Historical population coverage' });
  await expect(page.getByLabel('Historical evidence locations')).toBeVisible();
  const village = evidence.locator('details').filter({ hasText: 'Çatalhöyük East' });
  await village.locator('summary').click();
  await expect(village).toContainText('600–800');
  await expect(village).toContainText('3,500–8,000');
  await expect(page.getByRole('slider')).toHaveCount(1);
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export historical evidence' }).click();
  const json = JSON.parse(await readFile((await (await downloading).path())!, 'utf8'));
  expect(json.population_cases.find((r: { id: string }) => r.id === 'catal:middle').value).toBeNull();
  expect(json.coverage_artifact.sha256).toHaveLength(64);
  await evidence.screenshot({ path: info.outputPath('historical-population.png') });
  await village.getByRole('link').click();
  await expect(page.getByLabel('Selected evidence')).toContainText('Earlier peak estimate');
});
test('census counts, geographic filtering, old pins and temporal toggle', async ({ page }) => {
  await page.goto(pilot(1860));
  const evidence = page.getByRole('region', { name: 'Historical population coverage' });
  await evidence.getByLabel('Evidence type').selectOption('condition:enumerated_enslavement');
  const nation = evidence.locator('details').filter({ hasText: 'United States' }).first();
  await nation.locator('summary').click();
  await expect(nation).toContainText('3,953,760');
  await expect(nation).toContainText('31,443,321');
  await evidence.getByLabel('Find a place').fill('Virginia');
  await expect(page).toHaveURL(/find=Virginia/);
  await page.reload();
  await expect(evidence.getByLabel('Find a place')).toHaveValue('Virginia');
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download this exact view', exact: false }).click();
  const bundle = JSON.parse(await readFile((await (await download).path())!, 'utf8'));
  const result = bundle.historical_representation;
  expect(result.filters).toEqual({ type: 'condition:enumerated_enslavement', place: 'Virginia' });
  expect(result.records.length).toBeGreaterThan(0);
  expect(result.records.every((r: { place: string }) => r.place.includes('Virginia'))).toBe(true);
  await page.goto(pilot(1821));
  await expect(evidence).toContainText('Sweden');
  await expect(
    evidence.getByLabel('Evidence type').locator('option[value="condition:clio_life_population"]'),
  ).toHaveCount(1);
  await page.getByLabel('Include bounded Atlas estimates').uncheck();
  await expect(
    evidence.getByLabel('Evidence type').locator('option[value="condition:clio_life_population"]'),
  ).toHaveCount(0);
  await page.goto(pilot(-9999));
  await expect(evidence).toContainText('217');
  await page.getByLabel('Historical analysis region').selectOption('0,30');
  await expect(evidence).toContainText('No compatible population frame');
  await page.goto(pilot(-4999).replace('r22', 'r21'));
  await expect(page.locator('.progress-panel')).toContainText('Historical evidence');
  await expect(evidence).toHaveCount(0);
});
test('mobile users can inspect a one-sided population estimate and find coverage in Sources', async ({
  page,
}, info) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(pilot(-1999) + '&find=Babylon#index-breakdown');
  const evidence = page.getByRole('region', { name: 'Historical population coverage' });
  const city = evidence
    .locator('details')
    .filter({ hasText: 'at least one documented town or city' })
    .first();
  await city.locator('summary').click();
  await expect(city).toContainText('At least 50,001');
  expect(await evidence.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
  await evidence.screenshot({ path: info.outputPath('babylon-mobile.png') });
  await page.goto('/?page=sources&release=' + release);
  await expect(page.getByRole('table')).toHaveCount(1);
  await expect(page.locator('.sources-ledger')).toContainText('3,518 of 7,023');
});
