import { execFileSync } from "node:child_process";

import { ENV_API } from "../playwright.config";

// Après le démarrage de l'API (base créée et migrée), les comptes de test sont recréés avec les secrets de cette
// exécution ; rien n'est affiché.
export default function preparation() {
  execFileSync("uv", ["run", "python", "-m", "app.seed_e2e", "comptes"], {
    cwd: "backend",
    env: ENV_API,
    stdio: ["ignore", "ignore", "inherit"],
  });
}
