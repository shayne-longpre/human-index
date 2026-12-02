import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const release = 'atlas-mvp-2026-12-01-r28';
const pageUrl = '/?release=' + release;

test('BCE material drilldown shows the dated building distribution and exports its sources', async ({
  page,
}, info) => {
  await page.goto(pageUrl + '&metric=condition:index_material&year=-9999');
  await page.getByRole('button', { name: /Within-settlement housing inequality/ }).click();
  await expect(page).toHaveURL(/year=-9999/);
  await page.getByRole('button', { name: /Wadi Faynan 16/ }).click();
  const detail = page.getByRole('complementary', { name: 'Selected evidence' });
  await expect(detail).toContainText('0.274');
  await expect(detail).toContainText('Period summary');
  const sample = detail.getByRole('region', { name: 'Measured housing sample' });
  await expect(sample).toContainText('11 of 11');
  await expect(sample).toContainText('median 8.3 m²');
  await expect(sample.getByRole('table')).toBeVisible();
  await detail.scrollIntoViewIfNeeded();
  await page.screenshot({ path: info.outputPath('wadi-faynan-housing.png') });
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const view = JSON.parse(await readFile((await (await downloading).path())!, 'utf8'));
  const row = view.condition_evidence.observations.find((r: { id: string }) => r.id === 'housing:141136');
  expect(row.derivation.input_ids).toHaveLength(11);
  expect(row.evidence_kind).toBe('atlas_calculation');
  expect(row.attributes.buildings).toHaveLength(11);
  expect(row.value).toBeCloseTo(0.2737, 4);
});

test('the Babylon map marker opens the building sample behind its Gini', async ({ page }, info) => {
  await page.goto(pageUrl + '&metric=condition:housing_area_gini&year=-599&lng=44.4&lat=32.5&z=5&borders=0&cities=0&pitch=0&bearing=0');
  const map = page.locator('.map-canvas');
  await map.scrollIntoViewIfNeeded();
  const box = (await map.boundingBox())!;
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  await page.mouse.move(x, y);
  const tooltip = page.locator('.deck-tooltip');
  await expect(tooltip).toContainText('Babylon');
  await expect(tooltip).toContainText('0.839');
  await page.screenshot({ path: info.outputPath('babylon-housing-map.png') });
  await page.mouse.click(x, y);
  const detail = page.getByRole('complementary', { name: 'Selected evidence' });
  await expect(detail).toContainText('Calculated from measured floor areas');
  const sample = detail.getByRole('region', { name: 'Measured housing sample' });
  await expect(sample).toContainText('19 of 19');
  await expect(sample).toContainText('27,406.6 m²');
  await expect(sample).toContainText(/palace \(1\)/i);
});

test('Sources distinguishes the released regional sample from the outstanding global deposit', async ({
  page,
}) => {
  await page.goto(pageUrl + '&page=sources');
  await page.getByRole('searchbox').fill('Within-settlement housing inequality');
  const signal = page.locator('[data-indicator="housing_area_gini"]');
  await expect(signal).toContainText('1 / 2 source products in release');
  await signal.getByRole('button').click();
  await expect(page.getByText(/101 calculated from measured inputs/)).toBeVisible();
  const region = page.locator('tr.ledger-source').filter({ hasText: 'Chelazzi & Lawrence' });
  await expect(region).toContainText('Yes');
  const global = page.locator('tr.ledger-source').filter({ hasText: 'SiteGiniLevel' });
  await expect(global).toContainText('requires a free account to download SiteGiniLevel.csv');
  await expect(global).toContainText('No');
  await expect(global.getByRole('link')).toHaveAttribute('href', 'https://core.tdar.org/filestore/download/502392/793678');
});
