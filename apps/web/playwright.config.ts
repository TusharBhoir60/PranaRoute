import { defineConfig, devices } from '@playwright/test'

const port = Number(process.env.PRANAROUTE_WEB_TEST_PORT ?? 5173)
const baseURL = `http://localhost:${port}`

export default defineConfig({
  testDir: './tests',
  timeout: 45000,
  expect: { timeout: 10000 },
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  workers: 1,
  reporter: [['line'], ['html', { open: 'never' }]],
  use: {
    baseURL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: `npm run build && npm run preview -- --host localhost --port ${port} --strictPort`,
    url: baseURL,
    timeout: 120000,
    env: {
      VITE_FIXTURE_PREVIEW: 'false',
      VITE_SHOW_MODE_TOGGLE: 'false',
      VITE_DEMO_MODE: 'true',
      VITE_DISABLE_WEBSOCKET: 'false',
      VITE_API_BASE_URL: '/api/v1',
    },
  },
})
