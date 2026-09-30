import { defineConfig, devices } from "@playwright/test";

/**
 * Happy-path suite for the `dev` environment (demo login, short self-test
 * run). It needs the real api and the seeded demo tenant, so it runs on main
 * or manually through feature 002, never in PR CI.
 *
 * Set E2E_BASE_URL to the deployed web app. Without it, a local production
 * build is started on E2E_PORT and talks to INTERNAL_API_URL.
 */
const PORT = Number(process.env.E2E_PORT ?? 3100);
const BASE_URL = process.env.E2E_BASE_URL ?? `http://localhost:${PORT}`;

export default defineConfig({
  testDir: "./e2e",
  // Serial: the specs share one demo session and start runs on one tenant.
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "list" : [["html", { open: "never" }]],
  timeout: 60_000,
  expect: { timeout: 15_000 },

  use: {
    baseURL: BASE_URL,
    trace: "on-first-retry",
  },

  projects: [
    { name: "setup", testMatch: /auth\.setup\.ts/ },
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        storageState: "e2e/.auth/user.json",
      },
      dependencies: ["setup"],
    },
  ],

  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        command: `bun run build && bun run start --port ${PORT}`,
        url: `${BASE_URL}/api/v1/health`,
        reuseExistingServer: false,
        timeout: 300_000,
        stdout: "pipe",
        stderr: "pipe",
      },
});
