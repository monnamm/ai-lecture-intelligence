import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './tests/e2e',

  fullyParallel: false,
  workers: 1,
  retries: 0,

  timeout: 30_000,

  expect: {
    timeout: 10_000,
  },

  reporter: [
    ['list'],
    ['html', { open: 'never' }],
  ],

  use: {
    baseURL: 'http://127.0.0.1:5174',

    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off',

    serviceWorkers: 'block',
  },

  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
      },
    },
  ],

  webServer: {
    command:
      'npm run build && npm run preview -- --config vite.test.config.ts --host 127.0.0.1 --port 5174 --strictPort',

    url: 'http://127.0.0.1:5174',

    reuseExistingServer: false,

    timeout: 120_000,
  },
})
