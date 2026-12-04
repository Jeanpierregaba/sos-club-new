# TESTING — Stratégie de validation

## Boucle de retour automatique

Les commandes exactes sont dans `AGENTS.md`.

- Formatage automatique : hook `PostToolUse` de Claude Code (`.claude/hooks/format.mjs`) : Prettier pour le site et la documentation, Ruff pour l'API
- Lint : ESLint et Prettier (site), Ruff (API)
- Typecheck : `tsc` (site). L'API n'a pas de vérificateur de types pour l'instant : Pydantic valide à l'exécution
- Tests unitaires : Vitest (site), pytest sur une vraie base PostgreSQL (API)
- Tests end-to-end : la suite Playwright versionnée (spec 066, `e2e/`) joue les parcours de connexion (garde,
  connexion de chaque profil, erreurs, retour arrière, déconnexion, accès à l'admin) dans Chromium, en 375 px et en
  ordinateur : `npm run e2e` (base démarrée ; crée et migre `sosclub_e2e`, comptes jetables aux mots de passe
  générés à chaque exécution). Dans la CI, le job `e2e` suit `site` et `api` et bloque le déploiement ; la trace
  est jointe au run en cas d'échec. Les 3 parcours métier du PRD viendront sur cette base. L'agent pilote aussi
  le navigateur à la main (MCP Playwright ou panneau intégré) pour vérifier une page.

L'API se teste contre PostgreSQL, sans simulation : contraintes uniques, transactions et index partiels
font partie des règles à vérifier.

La suite complète tourne en parallèle (pytest-xdist, `-n auto --dist loadfile`) : chaque processus a sa propre base
(`sosclub_test_gw0`, `sosclub_test_gw1`…), créée et migrée au démarrage, et les tests d'un même fichier restent
ensemble. L'aller-retour des migrations n'est vérifié que par le premier processus (ou en série). En test, Argon2
prend des paramètres minimaux (même format argon2id) : le coût de production ne sert à rien ici et dominait la
création des comptes. Une seule suite à la fois : deux suites sur les mêmes bases se cassent mutuellement.

## Intégration continue

`.github/workflows/ci.yml`, à chaque pull request et à chaque push sur `main` :

- Site : installation figée, lint, typecheck, tests, build.
- API, avec un PostgreSQL 18 de service : installation figée, Ruff, migrations, pytest en parallèle.
- Audits de dépendances : `pip-audit` bloquant ; `bun audit` en avertissement jusqu'à la correction des
  failles connues (`TASKS.md`), puis bloquant.

Aucun merge si la CI échoue.

## Ce qui doit être testé pour chaque fonctionnalité

- Cas nominal
- Cas limites (vide, très long, caractères spéciaux, doublons, concurrence)
- Cas d'erreur (réseau, permissions, données invalides)
- Droits : un test par rôle, et un test d'accès à la ressource d'un autre club ou d'un autre élève

Les cas précis de chaque fonctionnalité sont listés dans sa spec (`docs/specs/NNN-nom/spec.md`).

## Fonctionnalités critiques : test écrit AVANT le code

Le sous-agent `test-writer` écrit d'abord le test, on vérifie qu'il échoue, puis on implémente :

- **Connexion et droits** : session expirée ou révoquée, rôle insuffisant, ressource d'un autre club.
- **Points** : chaque ligne du barème, idempotence sous requêtes simultanées, plafond quotidien, annulation.
- **Quiz** : réponses jamais exposées, dépassement du temps, 11 et 12 bonnes réponses sur 15, double envoi,
  points attribués une seule fois.
- **Enregistrement d'un club** : exactement 3 encadrants, emails et téléphones distincts, encadrant déjà pris.
- **Modération** : rien de public avant approbation ; un article modifié après publication repasse en modération.
- **Données d'élèves** : aucune réponse publique de l'API ne contient de coordonnées ni de nom complet.
- **Classements** : DRE et national, semestre et historique, égalités et ordre stable, clubs suspendus, anciens
  élèves, encadrants non vérifiés et comptes retirés exclus, scores décimaux, pagination, absence de semestre,
  aucune coordonnée ni identifiant utilisateur dans une charge publique, classement interne refusé hors du club.
- **Corrections de points** : motif et bornes, rôles refusés, aucune part de club, semestre et année, journal,
  idempotence, total négatif, annulation avec part de club et semestre d'origine, double annulation refusée.

## Checklist manuelle avant un commit important

- [ ] Parcours complet testé, pas seulement le chemin heureux
- [ ] Entrées invalides / vides
- [ ] Mobile à 320 px et réseau lent simulé
- [ ] Accessibilité clavier
- [ ] Tutoiement et absence de texte en anglais
