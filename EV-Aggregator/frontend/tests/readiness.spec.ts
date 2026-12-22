import { test, expect, type Page } from '@playwright/test';

test.beforeEach(async ({ page, request }) => {
  test.setTimeout(90000);
  const status = await (await request.get('/api/v1/status')).json();
  if (!status.browser_test || !status.demo_mode || status.database_driver !== 'sqlite')
    throw new Error('Use the isolated -BrowserTest database only.');
  await page.route('https://tile.openstreetmap.org/**', (route) => route.abort());
});

async function demo(page: Page, role: string) {
  await page.goto('/login');
  await page.getByTestId('demo-login-' + role).click();
  await expect(page).toHaveURL(new RegExp('/' + role + '/dashboard'));
}

test('Minimum power and demo status agree across cards and map', async ({ page }) => {
  await page.goto('/stations');
  await page.getByRole('button', { name: 'List', exact: true }).click();
  const power = page.getByLabel('Minimum power in kW');
  await expect(page.getByText('Demo Station', { exact: true }).first()).toBeVisible({ timeout: 12000 });
  await power.fill('22');
  await expect(page.getByText(/Vidyanagar Home Solar Charger/)).toHaveCount(0);
  await expect(page.getByText(/PB Road Express DC Plaza/)).toBeVisible();
  await expect(page.getByText('Verified Host', { exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Map', exact: true }).click();
  await page.locator('.ev-station-icon[title*="PB Road"]').first().click({ timeout: 10000 });
  await expect(page.locator('.leaflet-popup').getByText('Demo Station')).toBeVisible();
  await power.fill('31');
  await expect(page.getByText(/No stations matched/)).toBeVisible();
  await power.fill('');
  await page.getByLabel(/Verified Hosts Only/).check();
  await expect(page.getByText(/No stations matched/)).toBeVisible();
  await page.getByRole('button', { name: 'List', exact: true }).click();
  await expect(page.getByText('No matching charging stations')).toBeVisible();
});

test('Assistant cites the connector guide and declines unsupported warranty questions', async ({ page }) => {
  await demo(page, 'user');
  await page.goto('/user/assistant');
  const ask = async (q: string) => {
    await page.getByPlaceholder('Ask EV Assistant...').first().fill(q);
    await page.getByLabel('Send message').first().click();
  };
  await ask('Compare the Type 2 and CCS2 connectors.');
  await expect(page.getByText(/Source · Connectors And Compatibility/).last()).toBeVisible({
    timeout: 14000,
  });
  await ask('How many years is the warranty on an imported e-bike?');
  await expect(page.getByText(/couldn.t find an answer in the verified EV guides/).last()).toBeVisible({
    timeout: 14000,
  });
});

test('New host submits two files and an admin checks each before approval', async ({ page }) => {
  const suffix = String(Date.now());
  const hostName = 'Aruna Sample ' + suffix;
  const shop = 'Aruna Sample Shop ' + suffix;
  const station = 'Campus AC ' + suffix;
  const email = 'aruna.' + suffix + '@example.com';
  await page.goto('/host-register');
  await page.locator('form input').nth(0).fill(hostName);
  await page.locator('input[type=tel]').fill('+919945005891');
  await page.locator('input[type=email]').fill(email);
  await page.getByPlaceholder(/Vidyanagar EV Point/).fill(shop);
  for (const field of await page.locator('input[type=password]').all()) await field.fill('DemoUser@2026!');
  await page.getByRole('button', { name: 'Register as Host' }).click();
  await expect(page).toHaveURL(/host\/dashboard/, { timeout: 12000 });
  await page.goto('/host/verification');
  await page.getByPlaceholder('Applicant Full Name').fill(hostName);
  await page.getByPlaceholder('Contact Phone').fill('+919945005891');
  await page.getByPlaceholder(/Parking Details/).fill('Two bays');
  await page.getByPlaceholder(/Describe charger/).fill('Sample charging point, AC 7.4 kW');
  await page.getByPlaceholder(/Ownership/).fill('Fictional home owner');
  const boxes = page.locator('form input[type=checkbox]');
  expect(await boxes.count()).toBeGreaterThanOrEqual(7);
  for (const box of await boxes.all()) {
    await expect(box).not.toBeChecked();
    await box.check();
  }
  for (const kind of ['identity_demo_doc', 'charger_photo']) {
    const data = await page.evaluate((kind) => {
      const c = document.createElement('canvas');
      c.width = 180;
      c.height = 90;
      const ctx = c.getContext('2d')!;
      ctx.fillStyle = kind === 'charger_photo' ? 'green' : 'navy';
      ctx.fillRect(0, 0, 180, 90);
      ctx.fillStyle = 'white';
      ctx.fillText(kind === 'charger_photo' ? 'Test charger fixture' : 'Aruna Sample DEMO ONLY', 10, 42);
      return c.toDataURL().split(',')[1];
    }, kind);
    await page
      .locator('input[name=' + kind + ']')
      .setInputFiles({ name: kind + '.png', mimeType: 'image/png', buffer: Buffer.from(data, 'base64') });
  }
  await page.getByRole('button', { name: 'Submit Verification Application' }).click();
  await expect(page.getByText(/Charger photo received/)).toBeVisible({ timeout: 10000 });
  await page.getByTestId('header-logout-btn').click();
  await expect(page).toHaveURL(/login/);
  await demo(page, 'admin');
  await page.goto('/admin/verifications');
  const card = page.getByRole('heading', { name: new RegExp(hostName) }).locator('../../..');
  const approve = card.getByRole('button', { name: 'Approve', exact: true });
  await expect(approve).toBeDisabled();
  for (const btn of await card.getByRole('button', { name: /Download #/ }).all()) {
    const done = page.waitForEvent('download');
    await btn.click();
    await done;
  }
  for (const box of await card.getByRole('checkbox').all()) await box.check();
  await expect(approve).toBeEnabled();
  await approve.click();
  await expect(card.getByText('approved', { exact: true })).toBeVisible();
  await page.goto('/admin/dashboard');
  await page.getByLabel('Find a host or station').fill(shop);
  await expect(page.getByText('No station registered', { exact: true })).toBeVisible();
  await page.getByTestId('header-logout-btn').click();
  await expect(page).toHaveURL(/login/);
  await page.locator('input[type=email]').fill(email);
  await page.locator('input[type=password]').fill('DemoUser@2026!');
  await page.locator('form button[type=submit]').click();
  await expect(page).toHaveURL(/host\/dashboard/);
  await page.setViewportSize({ width: 390, height: 840 });
  await page.getByRole('link', { name: 'Register your first station' }).click();
  await page.getByPlaceholder('Station Name').fill(station);
  await page.getByPlaceholder('Approx Area / Locality').fill('Vidyanagar');
  await page.getByPlaceholder(/Full Address/).fill('Fictional testing address 42');
  await page.route('**/api/v1/places/reverse', (r) => r.fulfill({ body: 'null', contentType: 'application/json' }));
  await page.getByLabel('Interactive charging map').click({ position: { x: 180, y: 125 } });
  await page.getByLabel(/I confirm this pin/).check();
  const send = page.getByRole('button', { name: 'Register Charging Station' });
  await page.getByPlaceholder(/Selling Price/).fill('1');
  await send.click();
  await expect(page.getByText(/selling price must be at least/)).toBeVisible();
  await page.getByPlaceholder(/Selling Price/).fill('13');
  await send.click();
  await expect(page.getByText('Saved and confirmed in My Chargers.')).toBeVisible({ timeout: 12000 });
  await page.reload();
  await expect(page.getByRole('heading', { name: station })).toBeVisible();
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto('/host/dashboard');
  await expect(page.getByRole('region', { name: 'My charging stations' }).getByText(station)).toBeVisible();
  await page.getByTestId('header-logout-btn').click();
  await expect(page).toHaveURL(/login/);
  await demo(page, 'admin');
  await page.getByLabel('Find a host or station').fill(shop);
  await expect(page.getByRole('region', { name: 'Hosts and stations' }).getByText(station, { exact: false })).toBeVisible();
  await page.getByTestId('header-logout-btn').click();
  await expect(page).toHaveURL(/login/);
  await demo(page, 'user');
  await page.getByLabel('Search all host stations').fill(station);
  const listing = page.getByRole('region', { name: 'All host stations' });
  await expect(listing.getByText(station, { exact: true })).toBeVisible();
  await expect(listing.getByText(/Fictional testing address/)).toHaveCount(0);
  await listing.getByRole('link', { name: 'Check slots' }).click();
  await expect(page).toHaveURL(/user\/book\/\d+$/);
});

test('Forgot password opens a fresh one-time link and accepts the new login', async ({ page, request }) => {
  const email = 'reset.' + Date.now() + '@example.com';
  const reg = await request.post('/api/v1/auth/register', {
    data: {
      email,
      full_name: 'Reset Example',
      password: 'ExamplePass@2026!',
      confirm_password: 'ExamplePass@2026!',
    },
  });
  expect(reg.ok()).toBeTruthy();
  const reset = await request.post('/api/v1/auth/forgot-password', { data: { email } });
  const token = (await reset.json()).data.reset_token_demo;
  expect(typeof token).toBe('string');
  await page.goto('/forgot-password#token=' + encodeURIComponent(token));
  await expect(page.getByPlaceholder('New strong password')).toBeVisible();
  await expect(page).toHaveURL(/forgot-password$/);
  await page.getByPlaceholder('New strong password').fill('NewDemoPass@2026!');
  await page.getByPlaceholder('Confirm new password').fill('NewDemoPass@2026!');
  await page.getByRole('button', { name: 'Confirm New Password' }).click();
  await expect(page).toHaveURL(/login/);
  await page.locator('input[type=email]').fill(email);
  await page.locator('input[type=password]').fill('NewDemoPass@2026!');
  await page.locator('form button[type=submit]').click();
  await expect(page).toHaveURL(/user\/dashboard/);
});

test('A failed My Chargers request is distinct from an empty list and can be retried', async ({ page }) => {
  await demo(page, 'host');
  const path = '**/api/v1/stations/host/mine';
  await page.route(path, (r) => r.fulfill({ status: 503, json: { error: { message: 'Test outage' } } }));
  await page.goto('/host/chargers');
  await expect(page.getByText('Could not load your chargers.')).toBeVisible({ timeout: 10000 });
  await expect(page.getByText(/No chargers registered/)).toHaveCount(0);
  await page.unroute(path);
  await page.getByRole('button', { name: 'Retry loading chargers' }).click();
  await expect(page.getByRole('heading', { name: /Vidyanagar Home Solar Charger/ })).toBeVisible();
});
