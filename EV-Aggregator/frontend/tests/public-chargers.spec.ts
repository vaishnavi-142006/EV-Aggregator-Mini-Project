import { expect, test } from '@playwright/test';

test('Public results stay separate, handle unknown data and map pins on a phone', async ({
  page,
  request,
}) => {
  test.setTimeout(85000);
  const status = await (await request.get('/api/v1/status')).json();
  if (!status.browser_test || !status.demo_mode || status.database_driver !== 'sqlite')
    throw new Error('Use the isolated -BrowserTest database only.');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route('https://tile.openstreetmap.org/**', (route) => route.abort());
  let calls = 0;
  await page.route('**/places/public-chargers', async (route) => {
    calls++;
    const centre = route.request().postDataJSON();
    expect(centre.radius_km).toEqual(10);
    const p = {
      lat: centre.lat + 0.002,
      lon: centre.lon,
      operator: 'Test',
      address: 'Sample street',
      hours: '24/7',
      connector: null,
      power: null,
      free: null,
      total: null,
      price: null,
      checked_at: null,
    };
    await route.fulfill({
      json: {
        directory_limit: 40,
        warnings: [],
        stations: [
          { ...p, name: 'Nearby sample', id: 'geo:one', source: 'Geoapify', distance_km: 0.2 },
          {
            ...p,
            name: 'Network sample',
            id: 'vdy:one',
            source: 'VDYUT',
            lat: p.lat + 0.005,
            distance_km: 0.8,
            free: 1,
            total: 2,
            checked_at: new Date().toISOString(),
            price: 25.96,
          },
        ],
      },
    });
  });
  await page.goto('/stations');
  await page.getByRole('button', { name: 'Public networks' }).click();
  await expect(page.getByText('Sign in to search', { exact: true })).toBeVisible();
  expect(calls).toBe(0);
  await page.getByText('Sign in to search', { exact: true }).click();
  await page.getByTestId('demo-login-user').click();
  await expect(page).toHaveURL(/user\/chargers\/public/);
  await page.getByRole('button', { name: 'Search public chargers' }).click();
  await expect(page.getByText('Availability unknown')).toBeVisible();
  await expect(page.getByText('1 of 2 ports free')).toBeVisible();
  await expect(page.getByText(/₹25.96/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Book Charging Slot' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Directions' }).first()).toHaveAttribute(
    'href',
    /^https:\/\/www.google.com\/maps\/dir/,
  );
  await page.getByLabel('Sort public chargers').selectOption('price');
  await expect(page.locator('article').first()).toContainText('Network sample');
  await page.getByLabel('Free ports confirmed').check();
  await expect(page.locator('article')).toHaveCount(1);
  await page.getByRole('button', { name: 'Show map' }).click();
  await expect(page.locator('.ev-station-icon')).toHaveCount(1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.getByRole('button', { name: 'Drop pin for Search near' }).click();
  await page.getByLabel('Public charging stations map').click({ position: { x: 115, y: 99 } });
  await expect(page.locator('article')).toHaveCount(0);
  expect(calls).toBe(1);
  await page.getByRole('button', { name: 'Host stations' }).click();
  await expect(page.getByText('Demo Station', { exact: true }).first()).toBeVisible();
});
