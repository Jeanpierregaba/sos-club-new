# 060 — Plan technique

## Approche

Le catalogue reste la seule liste des droits. On y ajoute quatre modules et deux informations par module : une
note sur les droits empruntés, et une liste à part des zones réservées. `exiger_super_admin_pour` est remplacé par
`exiger_permission` sur les routes de l'activité, de la maintenance et du référentiel. La gestion des collaborateurs
et des rôles ne change pas. ADR-0008 reçoit une note.

## Fichiers touchés

- API, modifiés : `admin/catalogue.py` (modules, sensibles, notes, réservés), `admin/schemas.py` et `admin/router.py`
  (catalogue), `activite/router_admin.py`, `maintenance/router.py`, `maintenance/dependances.py` (contournement),
  `referentiel/router.py`, `cartes/router_admin.py`, `seed_commun.py` si besoin, `openapi.json`.
- API, créés : une migration (cartes recopiées depuis inscrits), `tests/test_catalogue_complet.py`.
- Site, modifiés : `components/admin/MatriceDroits.tsx` (notes, partie réservée, 375 px), `routes/_connecte/admin.tsx`
  (menu), `admin/activite.tsx`, `admin/maintenance.tsx`, `admin/referentiel*.tsx`, `admin/index.tsx`, `__root.tsx`
  (maintenance), `lib/admin.ts`, fichiers générés.
- Docs : `docs/decisions/0008-…` (note), `docs/SECURITY.md`, `TASKS.md`.

## Données (migration non destructive)

- Pour chaque ligne `permission (inscrits, modifier)` et `permission_role (inscrits, modifier)`, ajouter la même ligne
  avec `(cartes, modifier)`. Les suiveurs d'un rôle restent alignés, puisque rôle et personne reçoivent le même droit.
- Une ligne `(cartes, modifier)` sans `(inscrits, modifier)` n'ouvrait rien : elle est retirée. `(cartes, consulter)`
  aussi. Un rôle laissé sans droit reçoit, avec ses suiveurs, `(tableau_de_bord, consulter)`.
- Les noms des modules sont écrits en dur dans la migration. Le retour arrière retire les lignes `cartes`.
- Aucune autre table ne change : `permission` garde des couples (module, action) libres.

## API

- `GET /admin/catalogue` : chaque module reçoit `note` (texte ou nul). Nouveau champ `reserves` : liste de
  `{ id, libelle, detail }`.
- `GET /admin/moi` : `droits` contient les nouveaux modules ; le site s'en sert pour le menu.
- Activité : consulter, exporter. Maintenance : `GET` consulter, `PUT` modifier, annonce idem. Référentiel :
  `POST` créer, `PATCH` modifier. Cartes : modifier, toujours au niveau national.
- Contournement de la maintenance : super-administrateur, ou collaborateur actif, prêt (double authentification) et
  titulaire de `maintenance:modifier`.

## Dépendances

Aucune.

## Sécurité

- Refus journalisés comme les autres (`refuser`). Double authentification sur les droits sensibles.
- Les modules réservés ne sont pas dans `MODULES`, donc `droit_existe` les refuse : impossible de les donner.
- La règle des 24 heures après un changement d'e-mail s'applique déjà à tout droit sensible ajouté.

## Tests

- Écrits avant : migration (cartes recopiées, rien d'autre ajouté), accès aux trois zones par droit, contournement de la
  maintenance, refus des droits réservés.
- Site : grille (notes, partie réservée), menu selon les droits.
- Mise à jour des tests existants qui supposent « super-administrateur seul ».

## Risques

- Le contournement de la maintenance s'ouvre à d'autres : limité à un droit sensible, à des comptes prêts, et lu à
  chaque requête.
- Un test ou un écran qui lit encore `super_admin` pour ces zones : recherche systématique de `super_admin` dans le
  site et de `exiger_super_admin_pour` dans l'API.
