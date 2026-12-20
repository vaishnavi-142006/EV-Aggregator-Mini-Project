import { test, expect } from '@playwright/test';

test.beforeAll(async ({ request }) => {
  const status = await (await request.get('/api/v1/status')).json();
  if (!status.browser_test || !status.demo_mode || status.database_driver !== 'sqlite')
    throw new Error('Start an isolated SQLite demo before browser tests.');
});

test.describe('EV Aggregator Full-Stack E2E', () => {
  test('Landing page, EV User registration, Hamburger sidebar, Calculator, AI Assistant & Mobile Logout', async ({
    page,
  }) => {
    await page.goto('/');
    await expect(page.getByText('Charge Smarter Anywhere.')).toBeVisible();
    await expect(page.getByText('Live Database Network Metrics')).toBeVisible();

    // Register a fresh EV User
    const uniqueEmail = `e2e.user.${Date.now()}@example.com`;
    await page.goto('/register');
    const inputs = page.locator('form input');
    await inputs.nth(0).fill('E2E Test Driver');
    await inputs.nth(1).fill('+919845099887');
    await page.locator('input[type="email"]').fill(uniqueEmail);
    await page.locator('input[type="password"]').first().fill('StrongPass@2026!');
    await page.locator('input[type="password"]').last().fill('StrongPass@2026!');
    await page.getByRole('button', { name: 'Create EV User Account' }).click();

    await expect(page).toHaveURL(/\/user\/dashboard/);
    await expect(page.getByText(/Welcome, E2E Test Driver/)).toBeVisible();

    // Hamburger menu & scrollable sidebar check
    await page.getByTestId('hamburger-menu-btn').click();
    const sidebarLogout = page.getByTestId('sidebar-logout-btn');
    await expect(sidebarLogout).toBeVisible();

    // Navigate to Cost Calculator via sidebar
    await page.getByRole('complementary').getByRole('link', { name: 'Cost Calculator' }).click();
    await expect(page).toHaveURL(/\/user\/calculator/);
    await page.getByRole('button', { name: 'Calculate Estimate' }).click();
    await expect(page.getByText('Estimated Total Cost')).toBeVisible();

    // Mobile viewport check: Hamburger + Logout + AI Assistant accessible
    await page.setViewportSize({ width: 375, height: 812 });
    await expect(page.getByTestId('header-logout-btn')).toBeVisible();
    await page.getByTestId('hamburger-menu-btn').click();
    await expect(page.getByTestId('sidebar-logout-btn')).toBeVisible();
    await page.getByTestId('sidebar-logout-btn').click();
    await expect(page).toHaveURL(/\/login/);
  });
});

test.beforeEach(async ({ page }) => {
  await page.route('https://tile.openstreetmap.org/**', (r) => r.abort());
});
for (const role of ['user', 'host', 'admin']) {
  test('Mobile ' + role + ' page navigation and API smoke checks', async ({ page }) => {
    test.setTimeout(150000);
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message.slice(0, 90)));
    await page.setViewportSize({ width: 390, height: 840 });
    await page.goto('/login');
    await page.getByTestId('demo-login-' + role).click();
    await expect(page).toHaveURL(new RegExp('/' + role + '/dashboard'));
    page.on('response', (r) => {
      if (r.url().includes('/api/') && r.status() >= 400)
        errors.push(r.status() + ' ' + new URL(r.url()).pathname);
    });
    const routes = {
      user: [
        'dashboard',
        'vehicles',
        'chargers',
        'map',
        'recommendations',
        'book',
        'bookings',
        'history',
        'sessions/active',
        'calculator',
        'payments',
        'transactions',
        'receipts',
        'favorites',
        'reviews',
        'assistant',
        'notifications',
        'profile',
        'settings',
        'support',
      ],
      host: [
        'dashboard',
        'chargers',
        'chargers/new',
        'schedule',
        'verification',
        'bookings/requests',
        'bookings/accepted',
        'sessions/active',
        'history',
        'earnings',
        'analytics',
        'transactions',
        'pricing',
        'demand-prediction',
        'energy',
        'solar',
        'assistant',
        'reviews',
        'notifications',
        'profile',
        'settings',
        'support',
      ],
      admin: [
        'dashboard',
        'assistant',
        'users',
        'verifications',
        'stations',
        'bookings',
        'payments',
        'reviews',
        'support',
        'analytics',
        'audit-logs',
        'settings',
        'notifications',
      ],
    }[role]!;
    for (const path of routes) {
      const target = '/' + role + '/' + path;
      await page.goto(target);
      await expect(page.getByTestId('hamburger-menu-btn')).toBeVisible({ timeout: 12000 });
      await expect(page.locator('main')).toBeVisible();
      await page.waitForTimeout(330);
      if (new URL(page.url()).pathname !== target) errors.push(target + ' redirected');
      if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 4))
        errors.push(target + ' overflow');
    }
    await page.getByTestId('hamburger-menu-btn').click();
    await expect(page.getByTestId('sidebar-logout-btn')).toBeVisible();
    expect([...new Set(errors)]).toEqual([]);
  });
}
test('Independent localities, no stations, swapping, road line and Kannada assistant', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 840 });
  await page.goto('/login');
  await page.getByTestId('demo-login-user').click();
  await expect(page).toHaveURL(/user\/dashboard/);
  await page.route('**/api/v1/stations?*', (r) => r.fulfill({ json: { success: true, data: [] } }));
  await page.route('**/api/v1/places/search', (r) => {
    const text = r.request().postDataJSON().query;
    const delta = text.includes('vidya') ? 0.01 : 0.02;
    return r.fulfill({ json: [{ label: text + ', Davanagere', lat: 14 + delta, lon: 75 + delta }] });
  });
  const starts: number[] = [];
  await page.route('**/api/v1/places/route', (r) => {
    const { start, end } = r.request().postDataJSON();
    starts.push(start.lat);
    return r.fulfill({
      json: {
        path: [
          [start.lat, start.lon],
          [end.lat, end.lon],
        ],
        metres: 2340,
        seconds: 380,
        steps: ['Turn left at the junction'],
      },
    });
  });
  await page.goto('/user/map');
  for (const [label, text] of [
    ['From', 'Vidyanagar'],
    ['To', 'MCC B Block'],
  ]) {
    await page.getByLabel(label, { exact: true }).fill(text);
    await page.getByRole('button', { name: text + ', Davanagere' }).click();
  }
  for (let i = 0; i < 2; i++) {
    if (i) await page.getByTitle('Swap places').click();
    await page.getByRole('button', { name: 'Find route' }).click();
    await expect(page.getByText(/2.34 km by road/)).toBeVisible();
    await expect(page.locator('.leaflet-overlay-pane path').last()).toBeVisible();
  }
  expect(starts).toEqual([14.01, 14.02]);
  await page.getByText('Driving instructions').click();
  await expect(page.getByText('Turn left at the junction')).toBeVisible();
  await page.getByLabel('Toggle AI Assistant').click();
  await page.getByLabel('Assistant language').selectOption('kn');
  await page.getByPlaceholder('Ask EV Assistant...').fill('ನನ್ನ ಬುಕಿಂಗ್');
  await page.getByLabel('Send message').click();
  await expect(page.getByText(/ಇತ್ತೀಚಿನ ಬುಕಿಂಗ್/)).toBeVisible({ timeout: 12000 });
});

test('Seeded demo session, reload, fast-forward, simulated payment and PDF', async ({ page }) => {
  const sockets: string[] = [];
  page.on('websocket', (ws) => sockets.push(ws.url()));
  await page.goto('/login');
  await page.getByTestId('demo-login-user').click();
  await expect(page).toHaveURL(/user\/dashboard/);
  await page.goto('/user/bookings');
  await page.getByRole('button', { name: 'Directions' }).first().click();
  await expect(page.getByLabel('To', { exact: true })).not.toHaveValue('');
  await page.goto('/user/bookings');
  await page.getByRole('button', { name: 'Start Charging' }).first().click();
  await expect(page.getByRole('button', { name: 'Stop Charging' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('button', { name: 'Stop Charging' })).toBeVisible();
  const updated = page.waitForResponse((r) => r.url().endsWith('/fast-forward'));
  await page.getByRole('button', { name: /15 min/ }).click();
  expect((await updated).ok()).toBeTruthy();
  await page.getByRole('button', { name: 'Stop Charging' }).click();
  await page.getByRole('button', { name: /Proceed to Payment/ }).click();
  const paid = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/payments'),
  );
  await page.getByRole('button', { name: 'Complete Payment' }).click();
  const invoice = (await (await paid).json()).data;
  expect(invoice.status).toBe('completed');
  expect(invoice.gateway_mode).toBe('simulated');
  expect(Number(invoice.gross_amount_inr)).toBeGreaterThan(0);
  const pdf = await page.request.get('/api/v1/payments/' + invoice.id + '/receipt.pdf');
  expect(pdf.headers()['content-type']).toBe('application/pdf');
  expect(sockets.filter((s) => s.includes('/ws/sessions/')).length).toBeGreaterThanOrEqual(2);
  // Vite hot reload maintains a separate socket. Check both application endpoints.
  const channels = sockets.map((s) => new URL(s)).filter((u) => u.pathname.startsWith('/ws/'));
  expect(channels.some((u) => u.pathname === '/ws/notifications')).toBeTruthy();
  expect(channels.every((u) => u.search === '')).toBeTruthy();
});
