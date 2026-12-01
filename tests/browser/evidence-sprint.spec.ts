import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const release = 'atlas-mvp-2026-12-01-r27';
const base = '/?release=' + release + '&metric=condition:';
test('partial map, accessible evidence and exact export retain the actual bounds', async ({ page }, info) => {
  await page.goto(
    base +
      'index_progress&year=2023&evidence=index:progress:GBR:2023&borders=0&cities=0&lng=-1.2&lat=52.5&pitch=0&bearing=0&z=5',
  );
  const explorer = page.getByRole('region', { name: 'Explore the index' });
  await expect(explorer).toContainText('172 territories have a possible range');
  await expect(explorer).toContainText('81.1 to 92.3');
  await expect(page.locator('.legend')).toContainText('Partial score range');
  const map = page.locator('.map-canvas');
  await map.scrollIntoViewIfNeeded();
  const box = (await map.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await expect(page.locator('.deck-tooltip')).toContainText('81.1 to 92.3');
  await page.screenshot({ path: info.outputPath('uk-partial-range.png') });
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const bundle = JSON.parse(await readFile((await (await download).path())!, 'utf8'));
  const uk = bundle.condition_evidence.observations.find(
    (r: { support_id: string }) => r.support_id === 'GBR',
  );
  expect(uk.value).toBeNull();
  expect(uk.attributes.missing_weight_bounds[1] - uk.attributes.missing_weight_bounds[0]).toBeCloseTo(
    100 / 9,
  );
});
test('the change map exposes a real sign reversal in its tooltip and export', async ({ page }, info) => {
  await page.goto(
    base +
      'index_progress&year=2023&mode=change&from=2022&borders=0&cities=0&lng=24.7586&lat=59.4392&pitch=0&bearing=0&z=4&evidence=change:2022:index:progress:EST:2023',
  );
  const explorer = page.getByRole('region', { name: 'Explore the index' });
  await expect(explorer).toContainText('Direction flips');
  await expect(page.locator('.legend')).toContainText('Direction flips');
  const map = page.locator('.map-canvas');
  await map.scrollIntoViewIfNeeded();
  const box = (await map.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await expect(page.locator('.deck-tooltip')).toContainText('Direction flips');
  await page.screenshot({ path: info.outputPath('estonia-weight-sensitivity.png') });
  const pending = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const b = JSON.parse(await readFile((await (await pending).path())!, 'utf8'));
  expect(
    b.condition_evidence.observations.find((r: { support_id: string }) => r.support_id === 'EST').attributes
      .weight_sensitivity.flips,
  ).toBe(true);
});
test('early settlement layers and modern participation can be reached through the Atlas and Sources', async ({
  page,
}) => {
  await page.goto(base + 'index_progress&year=-2999');
  await page.getByRole('button', { name: /Settlement hierarchy/ }).click();
  await expect(page.locator('.condition-table')).toContainText('Uruk');
  await expect(page.locator('.condition-table')).toContainText('Middle Jomon');
  await page.goto(base + 'index_effective_voice&year=1850');
  await page
    .getByRole('button', { name: /Voluntary civic participation/ })
    .last()
    .click();
  await expect(page).toHaveURL(/year=1850/);
  await expect(page.locator('.condition-panel h2')).toContainText('79 known records');
  await page.goto('/?page=sources&release=' + release);
  await expect(page.locator('[data-indicator="civic_association_participation"]')).toContainText(
    'Voluntary civic participation',
  );
  await expect(page.locator('[data-indicator="policy_consultation"]')).toContainText(
    'routinely have a voice',
  );
  await page.locator('[data-indicator="civic_association_participation"] a').first().click();
  await expect(page.getByRole('region', { name: 'Explore the index' })).toContainText(
    'Effective participation',
  );
});
