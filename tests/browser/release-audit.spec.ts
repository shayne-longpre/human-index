import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const release = 'atlas-mvp-2026-11-28-r22';
const view = (metric: string, year: number) =>
  `/?release=${release}&metric=${metric}&year=${year}&borders=0`;

test('Sources opens from its manifest even when map data is unavailable', async ({ page }) => {
  const assets: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/atlas/releases/'))
      assets.push(new URL(request.url()).pathname.split('/').at(-1)!);
  });
  await page.route('**/countries.geojson', (route) => route.abort());
  await page.goto('/?page=sources&release=' + release);
  await expect(page.getByRole('table')).toBeVisible();
  expect(assets).toEqual(['manifest.json']);
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Skip to main content' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toBeFocused();
});

test('the Atlas verifies the actual bytes of its base population series', async ({ page }) => {
  await page.route('**/population.json', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, body: (await response.text()) + ' ' });
  });
  await page.goto(view('population_total', 2024));
  await expect(page.getByText(/Artifact checksum mismatch.*population.json/)).toBeVisible();
});

test('the modern index restores the selected region and weights without using historical evidence', async ({
  page,
}) => {
  await page.route('**/progress/history.json', (route) => route.abort());
  await page.goto(view('condition:progress_pilot', 2023));
  const panel = page.getByRole('region', { name: 'Index breakdown' });
  await panel.getByLabel('Region', { exact: true }).selectOption({ label: 'South Asia' });
  await panel.getByLabel('Domain weights').selectOption('survival_priority');
  const score = await panel.locator('p > strong').first().innerText();
  await page.reload();
  await expect(panel.getByLabel('Region', { exact: true })).toHaveValue('South Asia');
  await expect(panel.getByLabel('Domain weights')).toHaveValue('survival_priority');
  await expect(panel.locator('p > strong').first()).toHaveText(score);
  const pending = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const bundle = JSON.parse(await readFile((await (await pending).path())!, 'utf8'));
  expect(bundle.displayed_summary.region).toBe('South Asia');
  expect(bundle.displayed_summary.scenario).toBe('survival_priority');
  expect(
    bundle.displayed_summary.score.toLocaleString('en-US', { maximumFractionDigits: 1 }) + ' / 100',
  ).toBe(score);
  const breakdown = page.waitForEvent('download');
  await panel.getByRole('button', { name: 'Export index breakdown' }).click();
  expect(JSON.parse(await readFile((await (await breakdown).path())!, 'utf8'))).toEqual(
    bundle.displayed_summary,
  );
  await page.goBack();
  await expect(panel.getByLabel('Domain weights')).toHaveValue('equal');
  await expect(panel.getByLabel('Region', { exact: true })).toHaveValue('South Asia');
});

test('the source-only switch hides temporal lifespan inferences from the table and export', async ({
  page,
}) => {
  await page.goto(view('condition:life_band_inference', 1901));
  const table = page.locator('.condition-panel');
  await expect(table.getByRole('button', { name: 'Bulgaria', exact: true })).toBeVisible();
  await page.getByLabel('Include bounded Atlas estimates').uncheck();
  await expect(table.getByRole('heading')).toContainText('0 known records');
  const pending = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const bundle = JSON.parse(await readFile((await (await pending).path())!, 'utf8'));
  expect(bundle.condition_evidence.observations).toEqual([]);
});

test('known archaeological bounds have their own map key', async ({ page }) => {
  await page.goto(view('condition:catal_health_context', -6599));
  await expect(page.getByText('Reported bounds only')).toBeVisible();
  await expect(page.locator('.condition-table')).toContainText('600–800');
});

test('the Sources tree collapses under search and discloses shared-product coverage', async ({
  page,
}) => {
  await page.goto('/?page=sources&release=' + release);
  await page.getByRole('searchbox').fill('Dental caries');
  const row = page
    .getByRole('row')
    .filter({ has: page.getByRole('button', { name: 'Dental caries in archaeological samples' }) });
  await expect(row).toContainText('Counts and dates exclude the shared study-sample dataset.');
  await page.getByRole('button', { name: 'Collapse groups' }).click();
  await expect(row).toHaveCount(0);
  await page.getByRole('button', { name: 'Expand groups' }).click();
  await expect(row).toBeVisible();
});

test('an incomplete territory retains its reference population and zero covered residents', async ({
  page,
}) => {
  await page.goto(
    view('condition:progress_pilot', 2023) + '&evidence=pilot:ABW:2023&weights=survival_priority',
  );
  const panel = page.getByRole('region', { name: 'Index breakdown' });
  await expect(panel).toContainText('Insufficient coverage');
  const pending = page.waitForEvent('download');
  await page.getByRole('button', { name: /Download this exact view/ }).click();
  const bundle = JSON.parse(await readFile((await (await pending).path())!, 'utf8'));
  const aruba = bundle.condition_evidence.observations.find(
    (row: { support_id: string }) => row.support_id === 'ABW',
  );
  expect(aruba).toMatchObject({ value: null, status: 'unknown' });
  const score = bundle.displayed_summary.rows.ABW.scores.survival_priority;
  expect(aruba.attributes.missing_weight_bounds).toEqual([score.lower, score.upper]);
  expect(bundle.displayed_summary).toMatchObject({
    code: 'ABW',
    score: null,
    population_covered: 0,
    population_reference: 107359,
  });
});

test('an unavailable selected border prevents an exact-view download', async ({ page }) => {
  await page.route('**/history/*.geojson', (route) =>
    route.fulfill({ status: 503, body: 'Unavailable' }),
  );
  await page.goto('/?metric=population_total&year=-999&borders=1&surface=off&release=' + release);
  await expect(page.getByText('Boundary unavailable', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: /Download this exact view/ })).toBeDisabled();
});

test('the atlas requests only dated, visible city and boundary files', async ({ page }) => {
  const requests: string[] = [];
  page.on('request', (r) => {
    requests.push(new URL(r.url()).pathname);
  });
  await page.goto(view('population_total', 2023).replace('borders=0', 'borders=1') + '&surface=off');
  await expect(page.getByRole('button', { name: /Download this exact view/ })).toBeEnabled();
  const cities = () =>
    requests.filter((path) => path.endsWith('/historical-cities.json') || path.includes('/cities/'));
  expect(cities()).toHaveLength(0);
  expect(requests.filter((path) => path.includes('/history/'))).toHaveLength(1);
  await page.goto(view('population_total', 1000) + '&cities=0&surface=off');
  await expect(page.getByRole('button', { name: /Download this exact view/ })).toBeEnabled();
  expect(cities()).toHaveLength(0);
  await page.getByRole('button', { name: 'City estimates' }).click();
  await expect(page.getByText('125 source-specific city estimates')).toBeVisible();
  expect(
    cities()
      .map((path) => path.split('/').at(-1))
      .sort(),
  ).toEqual(['chandler_v2.json', 'historical-cities.json']);
});
