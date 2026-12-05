import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const release = 'atlas-mvp-2026-12-05-r30';
test('validation explains the independent hardship test and retains historical timing limits', async ({
  page,
}) => {
  await page.goto('/?page=sources&release=' + release + '#index-validation');
  const section = page.locator('#index-validation');
  await section.getByText('Population coverage and benchmark results', { exact: true }).click();
  await expect(section).toContainText('-0.762 across 82 territories');
  await expect(section).toContainText('11 agree, 13 disagree');
  await section.getByText('Can the three pillars be compared historically?', { exact: true }).click();
  await expect(section).toContainText('311 have evidence for two pillars and 0 for all three');
  await section.getByText('Remaining gaps in 2023', { exact: true }).click();
  await expect(section).toContainText('sole missing signal in 42');
  await section.getByLabel('Case studies').selectOption('Historical');
  const rows = section.locator('.case-list > li');
  await expect(rows).toHaveCount(15);
  await expect(rows.filter({ hasText: 'Period overlap only' })).toHaveCount(1);
  const catal = rows.filter({ hasText: 'Çatalhöyük East' });
  await catal.locator('summary').click();
  await expect(catal).toContainText('Konya Plain, Ceramic Neolithic');
  await expect(catal.getByRole('link', { name: /Administrative hierarchy/ })).toHaveAttribute('href', /41813/);
  const caral = rows.filter({ hasText: 'Supe Valley' });
  await caral.locator('summary').click();
  await expect(caral).toContainText('At least 2 settlement tiers');
  const london = rows.filter({ hasText: 'London' });
  await london.locator('summary').click();
  await expect(london).toContainText('337 people');
});
test('same U.S. dates expose spec-sensitive change and reproducible alternatives in the export', async ({
  page,
}) => {
  await page.goto(
    '/?release=' +
      release +
      '&metric=condition:index_progress&year=2021&mode=change&from=2019&evidence=change:2019:index:progress:USA:2021',
  );
  const panel = page.getByRole('region', { name: 'Explore the index' });
  await expect(panel).toContainText('ordinal coding 1.95');
  await expect(panel).toContainText('Sensitive');
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const data = JSON.parse(await readFile((await (await download).path())!, 'utf8'));
  const us = data.condition_evidence.observations.find((r: { support_id: string }) => r.support_id === 'USA');
  expect(us.value).toBeCloseTo(-0.25357445, 6);
  expect(us.attributes.robustness.recipes.ordinal).toBeCloseTo(1.94878666, 6);
  expect(us.attributes.robustness.recipes.geometric).toBeCloseTo(-0.26798691, 6);
});
