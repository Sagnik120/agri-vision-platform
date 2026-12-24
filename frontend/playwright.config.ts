import { defineConfig, devices } from "@playwright/test";

/**
 * Browser end-to-end tests. They expect a running stack (no Gemini, mock vision, demo login on):
 *   backend:  AGRIVISION_EXPERT_MODE=mock GEMINI_API_KEY= AGRIVISION_DEMO_LOGIN=true \
 *             AGRIVISION_CORS_ORIGINS=http://localhost:3100 uvicorn src.api.main:app --port 8100
 *   frontend: NEXT_PUBLIC_API_URL=http://localhost:8100 pnpm build && pnpm next start -p 3100
 * then: pnpm e2e   (override the URL with E2E_BASE_URL)
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3100",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } }, grepInvert: /@mobile/ },
    { name: "mobile", use: { ...devices["Pixel 7"] }, grep: /@mobile/ },
  ],
});
