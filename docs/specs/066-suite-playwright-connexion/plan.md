# 066 — Plan technique

## Approche

Playwright Test pilote le site construit (`npm run build` puis le serveur de production) contre l'API lancée par
uvicorn, sur une base PostgreSQL dédiée. Un script Python `app.seed_e2e` crée les comptes de test à partir de
variables d'environnement (mots de passe générés par la suite à chaque exécution, secret de double authentification
compris), sans rien écrire dans le dépôt. Les tests calculent le code TOTP du collaborateur avec `node:crypto`,
sans dépendance de plus.

`playwright.config.ts` déclare deux projets (`telephone` 375×812, `ordinateur`) et un `webServer` pour l'API et un
pour le site ; en CI, PostgreSQL vient d'un service du job, en local de `docker compose`.

## Fichiers touchés

- `package.json` : `@playwright/test` en dépendance de développement ; scripts `e2e` et `e2e:ui`.
- `playwright.config.ts` (nouveau).
- `e2e/` (nouveau) : `comptes.ts` (création des comptes via `app.seed_e2e`), `totp.ts`, `garde.spec.ts`,
  `connexion.spec.ts`, `retour-arriere.spec.ts`, `admin.spec.ts`.
- `backend/app/seed_e2e.py` (nouveau) : crée élève, encadreur vérifié, visiteur confirmé, compte suspendu,
  encadreur non vérifié, collaborateur avec double authentification ; refuse toute base dont le nom n'est pas
  `sosclub_e2e`.
- `.github/workflows/ci.yml` : job `e2e` (`needs: [site, api]`), service PostgreSQL, `npx playwright install
  --with-deps chromium`, artefact `playwright-report` en cas d'échec.
- `eslint.config.js`, `tsconfig.json` : inclure `e2e/`.
- `.gitignore` : `playwright-report/`, `test-results/`.
- `docs/TESTING.md`, `AGENTS.md` (commande), `TASKS.md` (petite tâche close).

## Données

Aucune migration. Base `sosclub_e2e` créée et migrée par la suite (`alembic upgrade head`) avant chaque exécution.

## API / interfaces

Aucune route nouvelle. La limite de connexions par IP reste active : la suite se connecte une fois par compte et
réutilise l'état de session (`storageState`) entre les tests d'un même profil.

## Dépendances

`@playwright/test` **1.65.1** (publiée le 2026-11-13, maintenue par Microsoft ; la 1.65.2 du 2026-12-01 est trop
récente pour la règle des deux semaines). Navigateur Chromium installé par `npx playwright install`. Doc à relire
via Context7 avant la configuration (`webServer`, `projects`, `storageState`).

## Sécurité

Mots de passe et secret TOTP générés à l'exécution, passés par variables d'environnement, jamais affichés ni
versionnés ; script de création verrouillé sur la base `sosclub_e2e` ; aucune protection (limites, double
authentification) désactivée pour les tests.

## Tests

La suite elle-même. Vérifier qu'elle échoue vraiment : casser volontairement la garde en local (redirection
retirée) et constater l'échec, puis remettre.

## Risques

- **Durée et fragilité en CI** : attendre des états (rôles, textes) plutôt que des délais ; un seul worker si la
  base partagée crée des courses.
- **Coût du job** : environ 2 à 4 minutes de plus par push ; acceptable tant qu'il ne dépasse pas 5 minutes.
- **Mise à jour des navigateurs** : épingler la version, la monter avec les autres dépendances du site.
