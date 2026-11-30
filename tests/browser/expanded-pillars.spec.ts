import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const release = 'atlas-mvp-2026-11-29-r25';
test('expanded Sources links to justice, survey poverty, schooling and the literacy evidence map', async ({
  page,
}) => {
  await page.goto('/?page=sources&release=' + release);
  const table = page.getByRole('table');
  await expect(table.locator('[data-indicator]')).toHaveCount(77);
  for (const [indicator, score] of [
    ['access_to_justice', '1,956'],
    ['poverty_depth', '897'],
    ['schooling_years', '2,306'],
  ]) {
    await expect(table.locator('[data-indicator="' + indicator + '"]')).toContainText(
      score + ' / 2,604 territory-years scored',
    );
  }
  const literacy = table.locator('[data-indicator="adult_literacy"]');
  await literacy.getByRole('button').click();
  await table.getByRole('link', { name: 'Adult literacy ↗', exact: true }).click();
  await expect(page.getByRole('combobox', { name: 'Measure', exact: true })).toHaveValue(
    'condition:adult_literacy',
  );
  await expect(page.locator('.condition-table')).toContainText('2024');
  await page.goto(
    '/?metric=condition:index_rights&year=2023&release=' + release + '&evidence=index:rights:IRQ:2023',
  );
  const panel = page.getByRole('region', { name: 'Explore the index' });
  await panel.getByRole('button', { name: /Access to justice/ }).click();
  await expect(panel).toContainText('37.50 index points');
  await expect(panel).toContainText('Women');
  await expect(panel).toContainText('Men');
});
test('change map and exported composite withhold a noncomparable poverty survey', async ({ page }) => {
  await page.goto(
    '/?metric=condition:index_progress&year=2023&from=2012&mode=change&release=' +
      release +
      '&evidence=change:2012:index:progress:ARM:2023',
  );
  const panel = page.getByRole('region', { name: 'Explore the index' });
  await expect(panel).toContainText('comparability spells');
  const downloaded = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const bundle = JSON.parse(await readFile((await (await downloaded).path())!, 'utf8'));
  const arm = bundle.condition_evidence.observations.find(
    (r: { support_id: string }) => r.support_id === 'ARM',
  );
  expect(arm.value).toBeNull();
  expect(arm.attributes.child_contributions['condition:index_material']).toBeNull();
  expect(arm.attributes.from_value).toBeGreaterThan(0);
  await page.goto(
    '/?metric=condition:index_progress&year=2023&release=' + release + '&evidence=index:progress:GBR:2023',
  );
  await expect(panel).toContainText('Missing in 2023 · Poverty depth at $3 a day');
});

test('justice map marker shows the selected territory’s paired score', async ({ page }, info) => {
  await page.goto(
    '/?metric=condition:index_justice&year=2023&release=' +
      release +
      '&borders=0&cities=0&lng=44.394&lat=33.3302&z=4&pitch=0&bearing=0',
  );
  const map = page.locator('.map-canvas');
  await map.scrollIntoViewIfNeeded();
  const bounds = (await map.boundingBox())!;
  const x = Math.round(bounds.x + bounds.width / 2),
    y = Math.round(bounds.y + bounds.height / 2);
  await page.mouse.move(x, y);
  await expect(page.locator('.deck-tooltip')).toContainText('Iraq');
  await expect(page.locator('.deck-tooltip')).toContainText('37.5');
  await page.screenshot({ path: info.outputPath('iraq-justice-map.png') });
});
