import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const release = 'atlas-mvp-2026-11-30-r26';
const query = '/?release=' + release + '&metric=condition:index_progress&year=2023';

test('survey-only selection updates map totals, the selected territory and exported change endpoints', async ({
  page,
}) => {
  await page.goto(query + '&evidence=index:progress:MEX:2023');
  const panel = page.getByRole('region', { name: 'Explore the index' });
  await expect(panel).toContainText('45 of 217 territories have a score (40.5% of reference residents)');
  await expect(panel).toContainText('42 survey-based · 3 with Atlas interpolation');
  await expect(panel).toContainText('interpolated between the 2022 and 2024 surveys');
  const toggle = page.getByLabel('Include bounded Atlas estimates between source dates');
  await toggle.uncheck();
  await expect(panel).toContainText('42 of 217 territories');
  await expect(panel).toContainText('No survey in this reporting year');
  await toggle.check();
  await panel.getByLabel('Map display').selectOption('change');
  await expect(panel).toContainText('2022: observed survey → 2023: interpolated');
  for (const enabled of [true, false]) {
    if (!enabled) await toggle.uncheck();
    const download = page.waitForEvent('download');
    await page.getByRole('button', { name: /Download this exact view/ }).click();
    const bundle = JSON.parse(await readFile((await (await download).path())!, 'utf8'));
    const mx = bundle.condition_evidence.observations.find(
      (r: { support_id: string }) => r.support_id === 'MEX',
    );
    expect(bundle.view.estimates_enabled).toBe(enabled);
    expect(mx.attributes.from_poverty_method).toBe('survey');
    if (enabled) {
      expect(mx.value).toBeCloseTo(mx.attributes.to_value - mx.attributes.from_value);
      expect(mx.attributes.poverty_years).toEqual([2022, 2024]);
    } else {
      expect(mx.value).toBeNull();
      expect(mx.attributes.child_contributions['condition:index_material']).toBeNull();
    }
  }
});

test('Sources reports survey and interpolation coverage separately for poverty depth', async ({ page }) => {
  await page.goto('/?page=sources&release=' + release);
  const row = page.locator('[data-indicator="poverty_depth"]');
  await expect(row).toContainText('2023 · 59 survey-based · 3 interpolated');
  await expect(row).toContainText('2 / 3 source products in release');
  await expect(row).toContainText('938 survey-based · 170 with Atlas interpolation');
  await expect(row.getByRole('link', { name: /WDI · survey selection/ })).toHaveAttribute(
    'href',
    /wdi-poverty-gap.json/,
  );
  await page.goto(query + '&evidence=index:progress:PHL:2023');
  await expect(page.getByRole('region', { name: 'Explore the index' })).toContainText(
    'observed survey · identified via WDI',
  );
});

test('Comoros has a selectable map marker with its evidence years', async ({ page }, info) => {
  await page.goto(query + '&borders=0&cities=0&lng=43.2418&lat=-11.6986&z=4&pitch=0&bearing=0');
  const map = page.locator('.map-canvas');
  await map.scrollIntoViewIfNeeded();
  const bounds = (await map.boundingBox())!;
  const x = bounds.x + bounds.width / 2,
    y = bounds.y + bounds.height / 2;
  await page.mouse.move(x, y);
  await expect(page.locator('.deck-tooltip')).toContainText('Comoros');
  await expect(page.locator('.deck-tooltip')).toContainText('interpolated between the 2020 and 2024 surveys');
  await page.screenshot({ path: info.outputPath('comoros-poverty-surveys.png') });
  await page.mouse.click(x, y);
  await expect(page.getByRole('complementary', { name: 'Selected evidence' })).toContainText('Comoros');
});
