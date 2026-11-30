import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';
test.use({ launchOptions: { args: ['--enable-unsafe-swiftshader'] } });
const rid = 'atlas-mvp-2026-11-29-r23';
const url = (metric: string, year: number) =>
  `/?metric=condition:index_${metric}&release=${rid}&year=${year}&borders=0&cities=0`;

test('map change, decomposition, history and download share the selected endpoints', async ({
  page,
}) => {
  await page.goto(
    url('progress', 2014) +
      '&evidence=change:2012:index:progress:IRQ:2014&mode=change&from=2012',
  );
  const panel = page.getByRole('region', { name: 'Explore the index' });
  await expect(panel).toContainText('−7.22'.replace('−', '-'));
  await expect(page.getByLabel('Compare from')).toHaveValue('2012');
  await expect(
    page.getByLabel(
      'Signed change in index points, logarithmic magnitude either side of zero',
    ),
  ).toBeVisible();
  const down = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const bundle = JSON.parse(
    await readFile((await (await down).path())!, 'utf8'),
  );
  const row = bundle.condition_evidence.observations.find(
    (r: { support_id: string }) => r.support_id === 'IRQ',
  );
  expect(row.value).toBeCloseTo(-7.2164966, 6);
  expect(bundle.displayed_summary.from).toBe(2012);
  await panel.getByRole('button', { name: /Quality of life/ }).click();
  await expect(panel).toContainText('Health & nutrition');
  await panel.getByRole('button', { name: /Health & nutrition/ }).click();
  await panel.getByRole('button', { name: /Child stunting/ }).click();
  await expect(panel).toContainText('% of children under five');
  await page.goBack();
  await expect(
    page.getByRole('combobox', { name: 'Measure', exact: true }),
  ).toHaveValue('condition:index_health');
  await panel.getByLabel('Map display').selectOption('level');
  await expect(page).not.toHaveURL(/mode=change/);
});
test('ancient categories have provenance and the single Sources ledger links both kinds of layer', async ({
  page,
}) => {
  await page.goto(url('progress', -9999));
  await expect(page.getByLabel('Historical evidence by pillar')).toBeVisible();
  await expect(page.locator('.condition-table')).toContainText(
    '20 to under 30 years',
  );
  await expect(page.getByRole('slider')).toHaveCount(1);
  await expect(page.getByLabel('Map display')).toHaveCount(0);
  await page.goto('/?page=sources&release=' + rid);
  await expect(page.getByRole('table')).toHaveCount(1);
  await expect(
    page.getByRole('link', { name: '⅓ of Human Progress ↗' }),
  ).toHaveCount(3);
  await page.getByLabel('BCE condition evidence').check();
  await page.getByLabel('Find a measure or source').fill('Attic Inscriptions');
  const leaf = page.locator('.ledger-indicator').first();
  await leaf.getByRole('button').click();
  await page
    .getByRole('link', {
      name: 'Assembly decision-making · Athens ↗',
      exact: true,
    })
    .first()
    .click();
  await expect(page.locator('.condition-table')).toContainText(
    'Assembly shares a documented decision',
  );
});

test.describe('rendered map', () => {
  test('the rendered Iraq marker changes color with the signed map value', async ({
    page,
  }, info) => {
    const { metricColor } = await import('../../apps/web/src/metricViews');
    await page.goto(
      url('progress', 2014) +
        '&mode=change&from=2012&lng=44.394&lat=33.3302&z=4&pitch=0&bearing=0',
    );
    const map = page.locator('.map-canvas');
    const display = page.getByLabel('Map display');
    for (const [mode, value, domain] of [
      ['change', -7.2164966, [-100, 100]],
      ['level', 64.21927375, [0, 100]],
    ] as const) {
      await display.selectOption(mode);
      await map.scrollIntoViewIfNeeded();
      const box = (await map.boundingBox())!;
      const x = Math.round(box.x + box.width / 2),
        y = Math.round(box.y + box.height / 2);
      await page.mouse.move(x, y);
      await expect(page.locator('.deck-tooltip')).toContainText('Iraq');
      await expect(page.locator('.deck-tooltip')).toContainText(
        value.toLocaleString('en-US', { maximumFractionDigits: 3 }),
      );
      await page.mouse.move(x + 45, y + 45);
      const expected = metricColor('condition:index_progress', value, [
        ...domain,
      ]).slice(0, 3);
      await expect
        .poll(async () => {
          const pixel = await page.screenshot({
            clip: { x, y, width: 1, height: 1 },
          });
          return page.evaluate(async (data) => {
            const img = new Image();
            img.src = 'data:image/png;base64,' + data;
            await img.decode();
            const ctx = document.createElement('canvas').getContext('2d')!;
            ctx.drawImage(img, 0, 0);
            return Array.from(ctx.getImageData(0, 0, 1, 1).data).slice(0, 3);
          }, pixel.toString('base64'));
        })
        .toEqual(expected);
      if (mode === 'change')
        await page
          .locator('.atlas-stage')
          .screenshot({ path: info.outputPath('iraq-change-map.png') });
    }
  });
});
