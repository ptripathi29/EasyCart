import { defineConfig, devices } from '@playwright/test';
import path from 'node:path';

const FRONTEND_ROOT = __dirname;
const BACKEND_ROOT = path.resolve(FRONTEND_ROOT, '..', 'backend');
const BACKEND_PYTHON = path.resolve(BACKEND_ROOT, '.venv', 'Scripts', 'python.exe');
const E2E_API_PORT = 8001;
const E2E_UI_PORT = 4201;
const E2E_API_URL = `http://127.0.0.1:${E2E_API_PORT}`;
const E2E_UI_URL = `http://127.0.0.1:${E2E_UI_PORT}`;

// Keep Chromium downloads off the cramped system drive when possible.
process.env.PLAYWRIGHT_BROWSERS_PATH ??= 'D:\\playwright-browsers';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  globalSetup: './e2e/global-setup.ts',
  outputDir: 'test-results',
  use: {
    baseURL: E2E_UI_URL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
    actionTimeout: 15_000,
    navigationTimeout: 30_000,
  },
  projects: [
    {
      // System Google Chrome — bundled Playwright Chromium is blocked by Windows App Control here.
      name: 'chromium',
      testIgnore: /journey\.recording\.spec\.ts/,
      use: {
        ...devices['Desktop Chrome'],
        channel: 'chrome',
      },
    },
    {
      // Always records video for the happy-path customer journey.
      name: 'chromium-journey-recording',
      testMatch: /journey\.recording\.spec\.ts/,
      use: {
        ...devices['Desktop Chrome'],
        channel: 'chrome',
        video: 'on',
        trace: 'on',
      },
    },
  ],
  webServer: [
    {
      command: `${BACKEND_PYTHON} scripts/run_e2e_api.py --host 127.0.0.1 --port ${E2E_API_PORT}`,
      cwd: BACKEND_ROOT,
      url: `${E2E_API_URL}/api/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...process.env,
        PLAYWRIGHT_BROWSERS_PATH: process.env.PLAYWRIGHT_BROWSERS_PATH ?? 'D:\\playwright-browsers',
      },
    },
    {
      command: `npx -p node@24 ng serve --host 127.0.0.1 --port ${E2E_UI_PORT}`,
      cwd: FRONTEND_ROOT,
      url: E2E_UI_URL,
      reuseExistingServer: false,
      timeout: 180_000,
      env: {
        ...process.env,
        API_PROXY_TARGET: E2E_API_URL,
        PLAYWRIGHT_BROWSERS_PATH: process.env.PLAYWRIGHT_BROWSERS_PATH ?? 'D:\\playwright-browsers',
      },
    },
  ],
});
