import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';
import axe from 'axe-core';

const release = 'atlas-mvp-2026-11-28-r18';

test('new life bands reach the display and exact-view export while r17 remains pinned', async ({ page }, info) => {
  await page.goto('/?metric=life_expectancy_at_birth&year=1960&borders=0');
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

test('Sources exposes historical hierarchy, honest readiness and working rights evidence links', async ({ page }, info) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto(`/?page=sources&release=${release}`);
  const section = page.getByRole('region', { name: 'Domains, questions and their evidence' });
  await expect(section.locator('details')).toHaveCount(8);
  await expect(section).toContainText('Vocabulary defined · claims not yet coded');
  await expect(section).toContainText('domain index planned; not computed');
  await section.getByText('Historical participation and rights vocabularies', { exact: true }).click();
  await expect(section).toContainText('Council restricted to elders');
  await expect(section).toContainText('Community deliberation or assembly');
  await section.getByText('Historical participation and rights vocabularies', { exact: true }).click();
  await section.screenshot({ path: info.outputPath('research-hierarchy-desktop.png') });
  await page.setViewportSize({ width: 390, height: 844 });
  await section.screenshot({ path: info.outputPath('research-hierarchy-mobile.png') });
  await page.addScriptTag({ content: axe.source });
  const serious = await page.evaluate(async () => {
    const result = await (window as typeof window & {
      axe: { run(root: Document): Promise<{ violations: Array<{ impact: string | null }> }> };
    }).axe.run(document);
    return result.violations.filter((item) => item.impact && ['serious', 'critical'].includes(item.impact));
  });
  expect(serious).toEqual([]);
  await section.getByRole('row').filter({ hasText: 'Government censorship of print/broadcast media' }).getByRole('link', { name: /Source table/ }).click();
  await expect(page.getByLabel('Source variable')).toHaveValue('vdem16-v2mecenefm_ord');
  await expect(page.locator('.economics-footer')).toContainText('20,803 known values');
  await expect(page.getByRole('region', { name: 'Institutional source observations' })).toContainText('Published source value');
  expect(errors).toEqual([]);
});
