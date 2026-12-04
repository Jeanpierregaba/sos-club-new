import { randomBytes } from "node:crypto";

import { defineConfig, devices } from "@playwright/test";

import { base32 } from "./e2e/totp";

// Suite des parcours de connexion (spec 066). Le site construit (`npm run build`) et l'API tournent sur des ports
// dédiés, derrière un petit relais qui joue le rôle de Caddy (/api vers l'API, le reste vers le site), contre la
// seule base `sosclub_e2e`. Les secrets sont générés à chaque exécution ; les workers les héritent du processus
// principal (`??=` : ce fichier est relu dans chaque worker).
const env = process.env;
env["E2E_MOT_DE_PASSE"] ??= randomBytes(18).toString("base64url");
env["E2E_SECRET_TOTP"] ??= base32(randomBytes(20));
env["E2E_CLE_CHIFFREMENT"] ??= `${randomBytes(32).toString("base64url")}=`;

const PORT_SITE_PUBLIC = Number(env["E2E_PORT"] ?? 3030);
const PORT_SITE = PORT_SITE_PUBLIC + 1;
const PORT_API = Number(env["E2E_PORT_API"] ?? 8031);
const ORIGINE = `http://localhost:${PORT_SITE_PUBLIC}`;
const BASE = env["E2E_DATABASE_URL"] ?? "postgresql+asyncpg://sosclub@127.0.0.1:5435/sosclub_e2e";

const commun = {
  ...env,
  E2E_PORT: String(PORT_SITE_PUBLIC),
  E2E_PORT_SITE: String(PORT_SITE),
  E2E_PORT_API: String(PORT_API),
} as Record<string, string>;
const api = {
  ...commun,
  DATABASE_URL: BASE,
  SITE_ORIGINE: ORIGINE,
  CLE_CHIFFREMENT: env["E2E_CLE_CHIFFREMENT"],
  ENVIRONNEMENT: "develop",
};

export default defineConfig({
  testDir: "e2e",
  globalSetup: "./e2e/preparation.ts",
  // Une seule base, des comptes partagés et une limite de connexions par adresse : un worker, pas de course.
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!env["CI"],
  retries: env["CI"] ? 1 : 0,
  timeout: 30_000,
  reporter: env["CI"] ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: ORIGINE,
    locale: "fr-FR",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },
  projects: [
    {
      name: "telephone",
      use: { ...devices["Pixel 7"], viewport: { width: 375, height: 812 } },
    },
    { name: "ordinateur", use: { ...devices["Desktop Chrome"] } },
  ],
  webServer: [
    {
      name: "API",
      cwd: "backend",
      command: `uv run python -m app.seed_e2e preparer && uv run uvicorn app.main:app --host 127.0.0.1 --port ${PORT_API}`,
      url: `http://127.0.0.1:${PORT_API}/health`,
      env: api,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      name: "Site",
      command: "node .output/server/index.mjs",
      url: `http://127.0.0.1:${PORT_SITE}/`,
      env: {
        ...commun,
        PORT: String(PORT_SITE),
        HOST: "127.0.0.1",
        API_URL_INTERNE: `http://127.0.0.1:${PORT_API}`,
      },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      name: "Relais",
      command: "node e2e/relais.mjs",
      url: `${ORIGINE}/connexion`,
      env: commun,
      reuseExistingServer: false,
      timeout: 30_000,
    },
  ],
});

export { api as ENV_API };
