import { defineConfig, devices } from "@playwright/test";

/**
 * Smoke suite for the dependency upgrade.
 *
 * This runs against the *production* build, not `next dev`, because several of
 * the things it guards only exist there: Tailwind's source scanning, the
 * `output: "standalone"` bundle, and the CSP headers from `next.config.ts`.
 *
 * The backend runs with `SKIP_DATABASE=true`, so no Cosmos or Azure
 * credentials are needed. The AI provider is never called: `chat.spec.ts`
 * intercepts `/api/v1/chat` and replays a canned SSE stream, which keeps the
 * suite deterministic while still exercising the assistant-ui data-stream
 * parsing path that the upgrade puts at risk.
 */
// Deliberately not 3000: a dev server is often already running there, and
// reusing it would silently test `next dev` instead of the production build.
const PORT = Number(process.env.E2E_PORT ?? 3100);
const BASE_URL = `http://localhost:${PORT}`;

export default defineConfig({
  testDir: "./e2e",
  // Serial: the specs share a session cookie and localStorage-backed threads.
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
    // The login route rejects requests without a client IP.
    extraHTTPHeaders: { "x-forwarded-for": "127.0.0.1" },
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

  webServer: [
    {
      command: `bun run build && bun run start --port ${PORT}`,
      url: `${BASE_URL}/api/v1/health`,
      // Never reuse: an existing listener on this port is not guaranteed to be
      // the production build this suite is meant to exercise.
      reuseExistingServer: false,
      timeout: 300_000,
      stdout: "pipe",
      stderr: "pipe",
    },
    {
      command: "uv run uvicorn main:app --port 8000",
      cwd: "services/api",
      url: "http://127.0.0.1:8000/health",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: { SKIP_DATABASE: "true" },
      stdout: "pipe",
      stderr: "pipe",
    },
  ],
});
