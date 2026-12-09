# 072 — Plan technique

## Modèle de données

- `Poste` (enum texte, `clubs/models.py`) : ajout de `secretaire_general`, `secretaire_general_adjoint`,
  `tresorier_general`, `tresorier_general_adjoint`, `coordonnateur_axe_1` à `_7`, `coordonnateur_adjoint_axe_1` à
  `_7`, `conseiller`. Les codes existants `vice_president` restent ; `secretaire`, `secretaire_adjoint`,
  `tresorier`, `tresorier_adjoint` sont **renommés** par la migration en leur forme « générale » (même rôle, nouvel
  intitulé), pour garder les titulaires actuels en place.
- `communication` et `organisation` restent dans l'enum comme anciens postes (l'historique les porte), absents de la
  liste des postes attribuables.
- Migration Alembic :
  1. contrainte CHECK de `poste_bureau.poste` élargie (nouveaux codes ; longueur 30 suffit) ;
  2. `UPDATE` des quatre codes renommés (lignes actives et historiques) ;
  3. retrait des lignes actives `communication` / `organisation` (`retire_le = now()`, `retire_par` nul) et une
     notification `club_poste` à chaque titulaire, en SQL ;
  4. `downgrade` : renommage inverse et contrainte d'origine, sans réattribuer les postes retirés. **Destructif** :
     il efface les postes créés par la spec (et leur historique) ; ne le lancer qu'après une sauvegarde et
     l'accord explicite de l'utilisateur (`docs/RULES.md`).

## API (`backend/app/clubs/`)

- `postes.py` (nouveau) : l'ordre, le groupe et les intitulés de chaque poste, et `intitule(poste, sexe, axes)` qui
  accorde au féminin, au masculin ou à la forme « /e ». Les axes (ordre → libellé) se lisent dans le référentiel.
- `bureau.py` : `NOMS` remplacé par `intitule` ; `attribuer` refuse un ancien poste (`Refus` 422).
- Schémas : `PosteAttribue`, `AffiliationDuClub`, `MembreClub`, `MembreFiche` gagnent `intitule` (calculé par l'API, le site
  n'a pas besoin du sexe) ; `MonClubSante` gagne `postes` : la liste ordonnée des 20 postes (`code`, `groupe`,
  `intitule` à la forme « /e ») ; le président gagne `president_intitule`.
- Régénération de `openapi.json` et de `schema.gen.ts`.

## Site

- `MonClubSante.tsx` : la liste du bureau vient de `club.postes`, groupée en trois sous-titres ; libellés et badges
  par `intitule`.
- `MembresEtBureau.tsx`, `ListeMembres.tsx`, `lib/clubs.ts` : `POSTES` en dur disparaît ; l'ordre du bureau suit
  un rang fourni par l'API (`rang` sur `MembreFiche`).

## Documentation

- ADR-0016 : amendement (bureau à 21 postes, intitulés accordés).
- PRD Q19 : mention de l'amendement.

## Tests

- `test_clubs_postes.py` : accords (féminin, masculin, inconnu), axe nommé, axe manquant, rang.
- `test_clubs_bureau.py` : attribution d'un poste d'axe, refus d'un ancien poste, notification accordée.
- `test_fiche_club_vie.py` : intitulé accordé dans « Membres et bureau ».
- Migration (dans `test_clubs_bureau.py`) : un trésorier et un chargé de communication posés avant la migration ;
  après, le trésorier est trésorier général et le chargé de communication libéré et prévenu.
- Vitest : groupes et intitulés dans `MonClubSante.test.tsx` et `FicheClub.test.tsx`.
