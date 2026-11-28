import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';

const release = 'atlas-mvp-2026-11-28-r18';

test('new life bands reach the display and exact-view export while r17 remains pinned', async ({ page }, info) => {
  await page.goto(`/?release=${release}&metric=life_expectancy_at_birth&year=1960&borders=0`);
  await expect(page).toHaveURL(new RegExp(release));
  await expect(page.locator('.legend-labels')).toHaveText('0255075100 years');
  await expect(page.locator('.life-bin-details')).toContainText('< 20 years');
  await expect(page.locator('.life-bin-details')).toContainText('20–<30 years');
  await expect(page.locator('.life-bin-details > div')).toHaveCount(10);
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download this exact view · JSON' }).click();
  const path = await (await downloadPromise).path();
  if (!path) throw new Error('Missing exact-view download');
  const bundle = JSON.parse(await readFile(path, 'utf8'));
  expect(JSON.stringify(bundle)).toContain('life-expectancy-historical-bands-v2');
  await page.locator('.atlas-stage').screenshot({ path: info.outputPath('life-low-bands-desktop.png') });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator('.life-bin-details').screenshot({ path: info.outputPath('life-low-bands-mobile.png') });
  await page.goto('/?release=atlas-mvp-2026-11-27-r17&metric=life_expectancy_at_birth&year=1960&borders=0');
  await expect(page.locator('.legend-labels')).toHaveText('4555657590 years');
  await expect(page.locator('.life-bin-details')).toContainText('< 50 years');
});

test('historical vocabulary is visible in the unified ledger with older evidence pinned', async ({ page }) => {
  await page.goto(`/?page=sources&release=${release}`);
  await page.getByLabel('Find a measure or source').fill('Assembly or council');
  await page.getByRole('button', { name: 'Assembly or council form', exact: true }).click();
  await expect(page.locator('.taxonomy-chips')).toContainText('Council restricted to elders');
  await expect(page.locator('.taxonomy-chips')).toContainText('Community deliberation or assembly');
  await expect(page.getByRole('table')).toHaveCount(1);
});
