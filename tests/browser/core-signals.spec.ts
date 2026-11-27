import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';
import axe from 'axe-core';

const release = 'atlas-mvp-2026-11-27-r17';

test('HYDE interpolation reaches the map, table and checksum-bearing export and can be disabled', async ({ page }, info) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto(`/?release=${release}&metric=population_total&year=-9499&borders=0`);
  await expect(page.getByText('Interpolated between 10000 BCE and 9000 BCE', { exact: true })).toBeVisible();
  await expect(page.getByText('Atlas interpolated raster total', { exact: false })).toBeVisible();
  await expect(page.getByRole('slider')).toHaveCount(1);
  await expect(page.getByRole('region', { name: /World map for -9499 HYDE baseline population grid/ })).toBeVisible();
  await page.getByText('Browse all 17,813 covered bins in an accessible table', { exact: true }).click();
  await expect(page.getByRole('region', { name: 'Population grid evidence table' }).locator('tbody tr')).toHaveCount(50);
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download this exact view · JSON' }).click();
  const path = await (await downloadPromise).path();
  if (!path) throw new Error('No downloaded bundle');
  const bundle = JSON.parse(await readFile(path, 'utf8'));
  const derived = bundle.population_surface.derived;
  expect(bundle.population_surface.snapshot).toBeNull();
  expect(bundle.view.estimates_enabled).toBe(true);
  expect(bundle.view.effective_dates.population_grid).toBe(-9499);
  expect(derived.dataset.interpolation.right_weight).toBe(0.5);
  expect(createHash('sha256').update(JSON.stringify(derived.dataset)).digest('hex')).toBe(derived.sha256);
  const expected = derived.dataset.interpolation.endpoints.reduce((sum: number, item: { reference: { published_bin_total_people: number } }) => sum + item.reference.published_bin_total_people / 2, 0);
  const total = derived.dataset.cells.reduce((sum: number, cell: number[]) => sum + cell[2], 0);
  expect(Math.abs(expected - total)).toBeLessThan(0.002);
  await page.getByLabel('Include bounded Atlas estimates between source dates').uncheck();
  await expect(page).toHaveURL(/estimates=0/);
  await expect(page.getByText(/No eligible HYDE baseline grid for 9500 BCE/)).toBeVisible();
  await expect(page.getByRole('region', { name: /World map for -9499 HYDE/ })).toHaveCount(0);
  await page.getByLabel('Include bounded Atlas estimates between source dates').check();
  await expect(page.getByText('Interpolated between 10000 BCE and 9000 BCE', { exact: true })).toBeVisible();
  await page.locator('.atlas-stage').screenshot({ path: info.outputPath('hyde-interpolated-map.png') });
  expect(errors).toEqual([]);
});

test('core institutional signals preserve original supports, placement decisions, categories and unknowns', async ({ page }, info) => {
  await page.goto(`/?release=${release}&metric=statutory_suffrage&year=2024&place=VD20&borders=0`);
  await expect(page.getByRole('heading', { name: 'United States of America', exact: true })).toBeVisible();
  await expect(page.locator('.inspector-value')).toContainText('100% of statutory adults');
  await expect(page.locator('.inspector')).toContainText('core-signal-display-crosswalk-v1');
  await page.getByRole('button', { name: 'Close inspector' }).click();
  await page.getByRole('button', { name: 'Open evidence table' }).click();
  await expect(page.locator('.table-section tbody tr')).toHaveCount(202);
  await page.getByLabel('Requested year number').fill('1820');
  await expect(page.locator('.population-panel')).toContainText('0 placed on modern reference outlines');
  const historicalRows = page.locator('.table-section tbody tr');
  expect(await historicalRows.filter({ hasText: 'Unplaced' }).count()).toBe(202);
  await page.getByLabel('Requested year number').fill('2024');
  await page.getByLabel('Measure', { exact: true }).selectOption('religion_policy');
  await expect(page.locator('.legend-ramp-religion')).toBeVisible();
  await expect(page.locator('.table-section')).toContainText('source category');
  await page.locator('.atlas-stage').screenshot({ path: info.outputPath('religion-policy-map.png') });
  await page.addScriptTag({ content: axe.source });
  const serious = await page.evaluate(async () => {
    const result = await (window as typeof window & {
      axe: { run(root: Document): Promise<{ violations: Array<{ impact: string | null }> }> };
    }).axe.run(document);
    return result.violations.filter((item) => item.impact && ['serious', 'critical'].includes(item.impact));
  });
  expect(serious).toEqual([]);
});

test('scalar interpolation is disclosed and source-only mode restores the missing value', async ({ page }) => {
  await page.goto(`/?release=${release}&metric=access_to_electricity&year=1992&place=UGA&estimates=1`);
  await expect(page.locator('.inspector')).toContainText('Atlas temporal estimate');
  await expect(page.locator('.inspector')).toContainText('1991 CE');
  await expect(page.locator('.inspector')).toContainText('1994 CE');
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download this exact view · JSON' }).click();
  const path = await (await downloadPromise).path();
  if (!path) throw new Error('No scalar bundle');
  const bundle = JSON.parse(await readFile(path, 'utf8'));
  const row = bundle.rows.find((item: { entity: { code: string } }) => item.entity.code === 'UGA');
  expect(row.metric.original_record_locator).toBeNull();
  expect(row.metric.interpolation.endpoints).toHaveLength(2);
  expect(row.metric.interpolation.source_artifact_sha256).toMatch(/^[a-f0-9]{64}$/);
  await page.getByLabel('Include bounded Atlas estimates between source dates').uncheck();
  await expect(page.locator('.inspector-value')).toContainText('Unknown');
  await expect(page.locator('.inspector')).not.toContainText('Atlas temporal estimate');
});

test('poverty and inequality have map and accessible table paths without manufactured survey years', async ({ page }) => {
  for (const id of ['poverty_headcount_3usd', 'welfare_gini']) {
    await page.goto(`/?release=${release}&metric=${id}&year=2020&borders=0`);
    await expect(page.getByRole('region', { name: /World map for 2020/ })).toBeVisible();
    await expect(page.locator('.population-panel')).toContainText('0 Atlas interpolations');
    await page.getByRole('button', { name: 'Open evidence table' }).click();
    await expect(page.locator('.table-section tbody tr')).toHaveCount(217);
    expect(await page.locator('.table-section tbody tr').filter({ hasText: 'Source value' }).count()).toBeGreaterThan(50);
  }
});
