# 056 — Plan technique

## Approche

L'axe est déjà dans les données de chaque version d'un rapport : on lit et on filtre par lui, sans nouvelle colonne
ni migration. Chacun voit l'axe de la version qu'il a le droit de voir : la dernière pour l'auteur, la dernière
soumise pour le club et l'équipe.

## Fichiers touchés

- `backend/app/rapports/axes.py` (créé) : axe d'une version, cartes et compteurs par axe.
- `backend/app/rapports/{schemas,service,router,router_admin,archive,export_pdf}.py` : création avec un axe, page d'un
  axe, axe dans les réponses, filtre, CSV et PDF.
- `src/routes/_connecte/rapports.axe.$code.tsx` (créé), `rapports.index.tsx`, `rapports.$id.tsx`,
  `admin/rapports.tsx`.
- `src/components/rapports/` : `CartesAxes.tsx` (créé), `ListeRapports`, `FormulaireRapport`, `ChampsRapport`.
- `src/lib/api/client.ts`, `schema.gen.ts` et `openapi.json` (générés).

## Données

Aucune modification du schéma, aucune migration.

## API / interfaces

- `POST /rapports` : `axe_code` facultatif ; 422 s'il est inconnu, inactif, ou donné pour un mensuel ou un bilan.
- `GET /rapports` : `axes` (cartes : axe, ouvert, soumis, approuvés ; compteurs nuls sans club en service).
- `GET /rapports/axes/{code}` : l'axe, les rapports visibles de cet axe, `peut_deposer` ; 404 si l'axe est inconnu, ou
  désactivé sans rapport visible.
- `RapportResume.axe` ; `LigneArchive.axe`, `PageArchive.axes` et filtre `axe` de l'archive et de son CSV.

## Dépendances

Aucune.

## Sécurité

La visibilité est celle de la spec 038, dans une seule fonction partagée par la liste et la page d'un axe. Les
compteurs ne portent que sur le club de la personne. Le périmètre de DRE de l'archive ne change pas.

## Tests

Droits et confidentialité en TDD (`backend/tests/test_rapports_axes.py`), archive et PDF, puis composants du site.
Les points sont couverts par `test_rapports_examen.py`, inchangé.

## Risques

Le président et l'encadreur voient des compteurs du club, jamais ses brouillons. `POST /rapports` sans axe reste
accepté par l'API (compatibilité) : l'axe reste exigé à la soumission.
