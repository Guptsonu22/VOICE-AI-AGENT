import fs from "node:fs";
import path from "node:path";
import { defineConfig } from "@playwright/test";

const localChromium = path.join(
  process.env.LOCALAPPDATA || "",
  "ms-playwright",
  "chromium-1259",
  "chrome-win64",
  "chrome.exe"
);

export default defineConfig({
  testDir: "./tests",
  timeout: 45_000,
  retries: 0,
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://127.0.0.1:5173",
    headless: true,
    launchOptions: fs.existsSync(localChromium)
      ? { executablePath: localChromium }
      : undefined,
  },
});
