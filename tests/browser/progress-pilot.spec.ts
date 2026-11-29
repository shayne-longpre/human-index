import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';
const release = 'atlas-mvp-2026-11-28-r21';
const url = (year: number) =>
  `/?metric=condition:progress_pilot&year=${year}&release=${release}&borders=0`;

test('modern pilot drills into components, regions, sensitivity and export', async ({ page }, info) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(url(2023));
  const panel = page.getByRole('region', { name: 'Index breakdown' });
  await expect(panel).toContainText('130 territories');
  await panel.getByLabel('Region', { exact: true }).selectOption({ label: 'South Asia' });
  await panel.getByLabel('Population', { exact: true }).selectOption('IND');
  await panel.getByText('Material security', { exact: false }).first().click();
  await expect(panel).toContainText('GDP per person');
  await panel.getByLabel('Domain weights').selectOption('survival_priority');
  await expect(panel).toContainText('40% weight');
  await expect(panel).toContainText('Published-input sensitivity');
  const download = page.waitForEvent('download');
  await panel.getByRole('button', { name: 'Export index breakdown' }).click();
  const result = JSON.parse(await readFile((await (await download).path())!, 'utf8'));
  expect(result.code).toBe('IND');
  expect(result.scenario).toBe('survival_priority');
  expect(result.score).toBe(result.rows.IND.scores.survival_priority.score);
  expect(result.trend).toHaveLength(12);
  await panel.screenshot({ path: info.outputPath('pilot-breakdown.png') });
  expect(errors).toEqual([]);
});

test('deep-time panel links sampled evidence and conserves regional population separately', async ({
  page,
}) => {
  await page.goto(url(-9999));
  const panel = page.locator('.progress-panel');
  await expect(panel).toContainText('Natufian');
  await expect(panel).toContainText('Incipient Jomon');
  await expect(panel.getByRole('link', { name: /Incipient Jomon.*paired evidence/ })).toBeVisible();
  await expect(panel).toContainText('modeled residents');
  await expect(page.getByRole('slider')).toHaveCount(1);
  await panel.getByLabel('Historical analysis region').selectOption('0,30');
  await expect(panel).not.toContainText('Natufian');
  await page.goto(url(-1749));
  await expect(panel).toContainText('Babylonia · stele SB 8');
  await panel.getByRole('link', { name: /Babylonia.*Remedy differentiated/ }).click();
  await expect(page.getByLabel('Selected evidence')).toContainText('Remedy differentiated');
  await page.goto(`/?page=sources&release=${release}`);
  await expect(page.getByRole('table')).toHaveCount(1);
  await page.getByLabel('Find a measure or source').fill('Dental caries');
  await page.getByRole('button', { name: 'Dental caries in archaeological samples' }).click();
  await expect(page.locator('.ledger-source')).toHaveCount(2);
});
