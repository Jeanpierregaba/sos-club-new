# Tâches — 076

- [x] 1. Migration `unaccent`.
- [x] 2. Tests du contexte par type de cible (écrits avant), puis `journal_contexte.py` et son test de couverture
      des `cible_type`.
- [x] 3. Tests des filtres et de la recherche (écrits avant), puis `service_journal.py` et les paramètres de
      `GET /api/admin/journal`.
- [x] 4. `GET /api/admin/journal/{id}` (références, adresse réseau du super-administrateur seulement), avec ses tests
      et ceux des droits.
- [x] 5. Export OpenAPI, `npm run api:types`, client du site (`chargerJournal`, `chargerEntreeJournal`).
- [x] 6. Catégories d'actions (`src/lib/journal.ts`, test de couverture) ; `FiltresJournal` : recherche, catégorie, action, profils, DRE, IESG, établissement, dates, pastilles ; tests.
- [x] 7. Liste enrichie (colonnes « Concerné » et « Établissement », lignes cliquables) et fiche latérale
      `?entree=` ; tests.
- [x] 8. e2e du journal ; vérification dans le navigateur (ordinateur et téléphone).
- [ ] 9. Documentation (spec 015, SECURITY.md, TASKS.md), relecture par `reviewer`.
