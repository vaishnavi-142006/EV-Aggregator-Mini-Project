import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  timeout: 45_000,
  use: {
    baseURL: 'http://localhost:5173',
    headless: true,
    launchOptions: process.env.EV_BROWSER
      ? { executablePath: process.env.EV_BROWSER, args: ['--no-sandbox', '--disable-dev-shm-usage'] }
      : {},
    viewport: { width: 1280, height: 800 },
  },
});
