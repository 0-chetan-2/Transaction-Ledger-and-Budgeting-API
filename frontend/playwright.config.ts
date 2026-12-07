import { defineConfig } from "@playwright/test";

const frontendBaseURL = "http://localhost:5173";
const e2eApiBaseURL = "http://localhost:8001";

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  expect: {
    timeout: 5_000,
  },
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  outputDir: "./test-results/e2e",
  globalSetup: "./e2e/global-setup.ts",
  use: {
    baseURL: frontendBaseURL,
    browserName: "chromium",
    headless: true,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run dev -- --host localhost --port 5173 --strictPort",
    url: `${frontendBaseURL}/login`,
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
    env: {
      VITE_API_BASE_URL: e2eApiBaseURL,
    },
  },
});
