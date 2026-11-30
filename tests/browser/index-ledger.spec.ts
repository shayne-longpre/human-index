import { expect, test } from '@playwright/test';
const release = 'atlas-mvp-2026-11-29-r24';
const url = '/?page=sources&release=' + release;

test('Sources follows the scored tree through subindices to signal scales and source products', async ({
  page,
}, info) => {
  await page.goto(url);
  const table = page.getByRole('table');
  await expect(table).toHaveCount(1);
  const row = (metric: string) => table.locator('[data-node="condition:index_' + metric + '"]');
  await expect(row('progress')).toContainText('Average of 3 inputs, 33.33% each.');
  await expect(row('rights')).toContainText('13 territorial levels');
  await expect(row('material')).toContainText('Economics & Material Resources');
  await expect(row('quality')).toContainText('Low · 0–<25');
  await expect(row('quality').getByRole('button')).toHaveAttribute('aria-expanded', 'true');
  await expect(row('health').getByRole('button')).toHaveAttribute('aria-expanded', 'true');
  const stunting = table.locator('[data-indicator="stunting"]');
  await expect(stunting).toContainText('8.33% of index');
  await expect(stunting).toContainText('High · 15 or less');
  await expect(stunting).toContainText('Joint Malnutrition Estimates');
  await stunting.getByRole('button').click();
  await expect(table.locator('.ledger-source')).toContainText('✓ Yes');
  await page.getByLabel('Find a measure or source').fill('Systematic torture');
  await expect(table.locator('.ledger-indicator')).toHaveCount(1);
  await expect(table.locator('.ledger-indicator')).toContainText('4 No state torture');
  await expect(row('rights')).toContainText('33.33%');
  await page.getByLabel('Find a measure or source').fill('');
  await page.getByRole('button', { name: 'Collapse groups' }).click();
  await expect(table.locator('[data-indicator]')).toHaveCount(0);
  await page.getByRole('button', { name: 'Expand groups' }).click();
  const ids = await table
    .locator('[data-indicator]')
    .evaluateAll((els) => els.map((e) => e.getAttribute('data-indicator')));
  expect(ids.length).toBe(75);
  expect(new Set(ids).size).toBe(75);
  await row('material').getByRole('link').click();
  await expect(page.getByRole('region', { name: 'Explore the index' })).toContainText(
    'Economics & Material Resources',
  );
  await expect(page.getByRole('combobox', { name: 'Measure', exact: true })).toHaveValue(
    'condition:index_material',
  );
  await page.goto(url);
  await expect(table.locator('[data-indicator]')).toHaveCount(75);
  await page.screenshot({ path: info.outputPath('sources-index-hierarchy.png') });
});

test('the default ledger lists every signal and distinguishes acquisition from release work', async ({
  page,
}) => {
  await page.goto(url);
  const rows = page.locator('[data-indicator]');
  const status = page.getByLabel('Delivery status');
  await expect(rows).toHaveCount(75);
  await page.getByRole('button', { name: 'Collapse groups' }).click();
  await page.getByRole('link', { name: 'Browse supporting signals' }).click();
  await expect(rows).toHaveCount(66);
  await expect(page.locator('[data-indicator="famine_evidence"]')).toContainText('Source selection needed');
  const inequality = page.locator('[data-indicator="inequality"]');
  await expect(inequality.locator('.ledger-status')).toHaveText(['◐ Some', '◐ Some']);
  await status.selectOption('remaining');
  await expect(rows).toHaveCount(27);
  await status.selectOption('acquisition');
  await expect(rows).toHaveCount(7);
  await expect(inequality).toBeVisible();
  await page.reload();
  await expect(status).toHaveValue('acquisition');
  await status.selectOption('integration');
  await expect(rows).toHaveCount(14);
  await expect(page.locator('[data-indicator="access_to_justice"] .ledger-status')).toHaveText([
    '✓ Yes',
    '◐ Some',
  ]);
  await status.selectOption('selection');
  await expect(rows).toHaveCount(6);
  await page.getByLabel('Data vertical').selectOption('quality');
  await expect(rows).toHaveCount(2);
  await page.getByLabel('Find a measure or source').fill('disease');
  await expect(rows).toHaveCount(1);
  await expect(rows).toContainText('Disease burden');
});

test('BCE evidence and unfinished research remain reachable in one ledger', async ({ page }) => {
  await page.goto(url);
  await page.getByLabel('BCE condition evidence').check();
  await page.getByLabel('Find a measure or source').fill('Attic Inscriptions');
  const leaf = page.locator('.ledger-indicator').first();
  await leaf.getByRole('button').click();
  await expect(
    page.getByRole('link', { name: 'Assembly decision-making · Athens ↗', exact: true }).first(),
  ).toBeVisible();
  await expect(page.getByRole('table')).toHaveCount(1);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.locator('.ledger-scroll').evaluate((el) => el.scrollWidth > el.clientWidth)).toBe(true);
});
