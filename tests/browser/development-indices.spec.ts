import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const release = 'atlas-mvp-2026-12-06-r31';

test('Sources opens the exact published historical benchmark discrepancy', async ({ page }) => {
  await page.goto('/?page=sources&release=' + release + '#index-validation');
  await page.getByText('Population coverage and benchmark results', { exact: true }).click();
  const audit = page.getByRole('region', { name: 'Development index inputs' });
  await expect(audit).toContainText('6,365 published UNDP country-year scores');
  await expect(audit).toContainText('0.99 points');
  await audit.getByRole('link', { name: /Argentina, 1965/ }).click();
  const detail = page.getByRole('complementary', { name: 'Selected evidence' });
  await expect(detail).toContainText('Argentina');
  await expect(detail).toContainText('Table 8 AHDI!N4');
  await expect(page.getByRole('combobox', { name: 'Measure', exact: true })).toHaveValue('condition:ahdi');
});

test('education drills into expected schooling and 1870 exports the source-constrained range', async ({ page }) => {
  await page.goto('/?release=' + release + '&metric=condition:index_quality&year=2023');
  const panel = page.getByRole('region', { name: 'Explore the index' });
  await panel.getByRole('button', { name: /Education/ }).first().click();
  await panel.getByRole('button', { name: /Expected years of schooling/ }).click();
  await expect(page.getByRole('combobox', { name: 'Measure', exact: true })).toHaveValue('condition:index_expected_schooling');
  await page.goto('/?release=' + release + '&metric=condition:index_progress&year=1870&borders=0&cities=0');
  await expect(page.getByRole('combobox', { name: 'Measure', exact: true })).toHaveValue('condition:index_progress');
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const bundle = JSON.parse(await readFile((await (await download).path())!, 'utf8'));
  const row = bundle.condition_evidence.observations.find(
    (r: { attributes: { native_id?: string } }) => r.attributes.native_id === 'development_bounds:ahdi-country-4:1870',
  );
  expect(row.value).toBeNull();
  expect(row.attributes.known_signals).toEqual(['life']);
  expect(row.attributes.native_bounds[0]).toBeCloseTo(1.01137, 4);
  expect(row.attributes.native_bounds[1]).toBeCloseTo(95.45581, 4);
});
