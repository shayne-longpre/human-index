import { expect, test, type Page } from '@playwright/test';
import { readFile } from 'node:fs/promises';
import { metricColor } from '../../apps/web/src/metricViews';

test.use({ launchOptions: { args: ['--enable-unsafe-swiftshader'] } });

async function indiaMarker(page: Page, score: number) {
  const map = page.locator('.map-canvas');
  await map.scrollIntoViewIfNeeded();
  const box = (await map.boundingBox())!;
  const x = Math.round(box.x + box.width / 2),
    y = Math.round(box.y + box.height / 2);
  await page.mouse.move(x, y);
  await expect(page.locator('.deck-tooltip')).toContainText(
    'India' + score.toLocaleString('en-US', { maximumFractionDigits: 1 }) + ' points / 100',
  );
  // Sample the unhighlighted marker in the rendered map, away from its outline.
  await page.mouse.move(x + 45, y + 45);
  const expected = metricColor('condition:progress_pilot', score, [0, 100]).slice(0, 3);
  await expect
    .poll(async () => {
      const pixel = await page.screenshot({ clip: { x, y, width: 1, height: 1 } });
      return page.evaluate(async (png) => {
        const image = new Image();
        image.src = 'data:image/png;base64,' + png;
        await image.decode();
        const ctx = document.createElement('canvas').getContext('2d')!;
        ctx.drawImage(image, 0, 0);
        return [...ctx.getImageData(0, 0, 1, 1).data].slice(0, 3);
      }, pixel.toString('base64'));
    })
    .toEqual(expected);
}

test('published weights agree in marker color, hover, table, territory breakdown and exact export', async ({
  page,
}) => {
  await page.goto(
    '/?metric=condition:progress_pilot&year=2023&region=South+Asia&evidence=pilot:IND:2023&borders=0&cities=0&lng=77.225&lat=28.6353&z=4&pitch=0&bearing=0',
  );
  const panel = page.getByRole('region', { name: 'Index breakdown' });
  const row = page
    .locator('.condition-table tr')
    .filter({ has: page.getByRole('button', { name: 'India', exact: true }) });
  for (const [scenario, expected] of [
    ['equal', 76.96038021819312],
    ['survival_priority', 74.10209904634938],
  ] as const) {
    await panel.getByLabel('Domain weights').selectOption(scenario);
    const display = expected.toLocaleString('en-US', { maximumFractionDigits: 1 });
    await expect(panel).toContainText(display + ' / 100');
    await expect(row).toContainText(display + ' points / 100');
    await indiaMarker(page, expected);
    const download = page.waitForEvent('download');
    await page.getByRole('button', { name: /Download this exact view/ }).click();
    const bundle = JSON.parse(await readFile((await (await download).path())!, 'utf8'));
    const evidence = bundle.condition_evidence;
    const india = evidence.observations.find((r: { support_id: string }) => r.support_id === 'IND');
    expect(india.value).toBe(bundle.displayed_summary.score);
    expect(india.value).toBe(expected);
    expect(india.original_record_locator).toContain('/IND/scores/' + scenario);
    expect(evidence.transform.parameters.panel_sha256).toBe(
      bundle.provenance.release_manifest.artifacts[evidence.transform.parameters.panel_file].sha256,
    );
    expect(evidence.observations.some((r: { support_id: string }) => r.support_id === 'USA')).toBe(
      false,
    );
  }
});
