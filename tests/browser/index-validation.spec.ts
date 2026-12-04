import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const release = 'atlas-mvp-2026-12-05-r29';
const sources = '/?page=sources&release=' + release + '#index-validation';

test('the case ledger exposes period, evidence, missing cases and matching Atlas links', async ({
  page,
}) => {
  await page.goto(sources);
  const ledger = page.locator('#index-validation');
  await expect(ledger.locator('.case-list > li')).toHaveCount(15);
  await expect(ledger).toContainText('Comparable full Index changes in 8 of 15 cases');
  await expect(ledger.locator('.case-status', { hasText: 'Opposite' })).toHaveCount(1);
  const indonesia = ledger.locator('.case-list li').filter({ hasText: 'Indonesia' });
  await indonesia.locator('summary').click();
  await expect(indonesia).toContainText('0.01982 → 0.01731');
  const usa = ledger.locator('.case-list li').filter({ hasText: 'United States' });
  await usa.locator('summary').click();
  await expect(usa).toContainText('1.95 points');
  await expect(usa).toContainText('78.79 → 76.33');
  await expect(usa).toContainText('0.936 → 0.921');
  const composite = await usa.getByRole('link', { name: 'Inspect the composite' }).getAttribute('href');
  await ledger.getByLabel('Case studies').selectOption('Historical');
  await expect(ledger.locator('.case-list > li')).toHaveCount(15);
  await expect(ledger.locator('.case-status', { hasText: 'Insufficient evidence' })).toHaveCount(4);
  const cahokia = ledger.locator('.case-list li').filter({ hasText: 'Cahokia' });
  await cahokia.locator('summary').click();
  await expect(cahokia).toContainText('2 → 4–5');
  await expect(cahokia.getByRole('link', { name: 'Open measure' })).toHaveAttribute('href', /year=1100/);
  await page.goto('/' + composite);
  const panel = page.getByRole('region', { name: 'Explore the index' });
  await expect(panel.getByLabel('Map display')).toHaveValue('change');
  await expect(panel).toContainText('1.95');
  await expect(page.locator('.legend')).toContainText('Clear gain');
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const bundle = JSON.parse(await readFile((await (await download).path())!, 'utf8'));
  const us = bundle.condition_evidence.observations.find(
    (r: { support_id: string }) => r.support_id === 'USA',
  );
  expect(us.value).toBeCloseTo(1.94878666, 6);
  expect(Object.keys(us.attributes.robustness.omissions)).toHaveLength(17);
  expect(bundle.displayed_summary.color_scale.threshold_points).toBe(0.5);
});

test('provider poverty supports a displayed level and is excluded from change', async ({ page }) => {
  await page.goto(
    '/?release=' + release + '&metric=condition:index_progress&year=2023&evidence=index:progress:GBR:2023',
  );
  const panel = page.getByRole('region', { name: 'Explore the index' });
  await expect(panel).toContainText('89 of 217 territories have a score (64.4% of reference residents)');
  await expect(panel).toContainText('44 World Bank modeled levels');
  await expect(panel).toContainText('nearby national survey years');
  const toggle = page.getByLabel('Include Atlas interpolation and World Bank reference-year levels');
  await toggle.uncheck();
  await expect(panel).toContainText('42 of 217 territories');
  await toggle.check();
  await panel.getByLabel('Map display').selectOption('change');
  await expect(panel).toContainText('World Bank reference-year estimates support levels only');
  await expect(panel).toContainText('23 fixed-cohort territories in the mean');
});
