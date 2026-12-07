# 068 — Plan technique

## Approche

Un nouveau domaine d'API, `backend/app/genie_imhotep/`, avec ses propres tables. Le championnat n'entre pas dans le
moteur de modération : une inscription n'est pas un contenu publié, mais une fiche administrative validée par l'équipe,
et les résultats sont saisis par l'équipe elle-même ([ADR-0020](../../decisions/0020-championnat-genie-imhotep.md)).

- **Inscription** : une ligne par club et par édition. Les élèves et les encadrants sont des références vers leur
  compte. Nom, prénoms, classe et téléphone de l'encadrant se lisent au moment de l'affichage : rien n'est recopié,
  sauf le contact facultatif de l'élève et les coordonnées du chef d'établissement, qui n'existent pas ailleurs.
- **Résultats** : une rencontre par ligne. La qualification se déduit des rencontres gagnées (et des « qualifiés sans
  rencontre »), elle n'est pas stockée à part : pas de double vérité.
- **Points** : une ligne de barème du club, `club.champion_genie_imhotep` (200), versée par `points.crediter_club` et
  retirée par `points.annuler` (ADR-0004).
- **Public** : la 1re édition reste en données figées (`src/lib/genie-imhotep-*.ts`). Les éditions suivantes viennent
  de l'API. Les pages de palmarès et de Hall of Fame choisissent leur source selon l'édition.

## Fichiers touchés

API, créés :

- `backend/app/genie_imhotep/models.py` : tables (voir Données).
- `backend/app/genie_imhotep/schemas.py` : entrées et réponses Pydantic, toutes suffixées `Genie` (`FicheGenie`,
  `EditionGenieAdmin`…) : un nom déjà pris par un autre domaine renommerait les schémas OpenAPI et casserait les types
  du site.
- `backend/app/genie_imhotep/editions.py` : créer, modifier, clore une édition ; édition ouverte ; état calculé.
- `backend/app/genie_imhotep/inscriptions.py` : fiche du club (lire, enregistrer, envoyer), validation et renvoi,
  signalements (élève ou encadrant qui a quitté le club), export CSV.
- `backend/app/genie_imhotep/resultats.py` : rencontres, qualifiés sans rencontre, règles de qualification, champion
  et points, joueurs primés.
- `backend/app/genie_imhotep/public.py` : éditions, clubs validés, rencontres, champion, primés, sans donnée
  personnelle.
- `backend/app/genie_imhotep/router.py` : routes de l'encadrant (`/api/mon-club/genie-imhotep`) et publiques
  (`/api/genie-imhotep`) ; `router_admin.py` : `/api/admin/genie-imhotep`.
- `backend/alembic/versions/<rev>_championnat_genie_imhotep.py` : tables, ligne du barème, et la 2e édition (numéro 2,
  2026-2027, coup d'envoi le 2027-03-01, inscriptions à planifier), pour que son compte à rebours reste en ligne.
- `backend/tests/test_genie_inscriptions.py`, `test_genie_resultats.py`, `test_genie_public.py`.

API, modifiés :

- `backend/app/main.py` : les trois routeurs.
- `backend/app/admin/catalogue.py` : module `genie_imhotep` (« Championnat Génie Imhotep »), actions consulter, créer,
  modifier, approuver, exporter ; consulter, approuver et exporter sont sensibles (noms et contacts d'élèves). Aucun
  rôle prédéfini ne le reçoit d'office, comme les modules de la spec 060 : le super-administrateur l'attribue.
- `backend/app/points/bareme.py` : `club.champion_genie_imhotep`, en service.
- `backend/app/seed_dev.py` : une édition ouverte et une inscription envoyée, sur les comptes de démonstration.
- `backend/openapi.json`, puis `src/lib/api/schema.gen.ts`.

Site, créés :

- `src/routes/_connecte/mon-club.genie-imhotep.tsx` : la fiche d'inscription de l'encadrant.
- `src/routes/_connecte/admin/genie-imhotep.tsx` (cadre), `genie-imhotep.index.tsx` (éditions),
  `genie-imhotep.$editionId.tsx` (inscriptions, la fiche choisie s'ouvre à côté par `?fiche=` ; onglets Rencontres et
  Primés au second temps).
- `src/components/genie-imhotep/` : `FicheInscription.tsx` (choix des élèves compris), `CarteGenieClub.tsx`,
  `FormEdition.tsx`, `DetailInscription.tsx`, puis `ListeRencontres.tsx`, `FormRencontre.tsx`, `ResultatsEdition.tsx`
  (public), et leurs tests.
- `src/lib/genie-imhotep.ts` : libellés des phases et des tours, règles d'affichage partagées.

Site, modifiés :

- `src/lib/api/client.ts` : fonctions des trois groupes de routes.
- `src/routes/_connecte/admin.tsx` : entrée « Génie Imhotep » du menu, visible avec « consulter ».
- `src/routes/_connecte/mon-club-sante.tsx` : carte « Championnat Génie Imhotep » pour l'encadrant, quand une
  édition est ouverte ou que le club est inscrit (la page « Mon Club Santé » est celle de l'encadrant).
- `backend/app/activite/chemins.json` : la page de l'encadrant entre dans la liste blanche des chemins.
- `src/routes/genie-imhotep/palmares/index.tsx` et `$edition.tsx`, `hall-of-fame/index.tsx` et `$edition.tsx` :
  éditions figées puis éditions de l'API ; une édition de l'API s'affiche avec `ResultatsEdition`.
- `src/lib/genie-imhotep-editions.ts` : ne garde que la 1re édition.
- `src/routes/genie-imhotep/inscription.tsx` : l'onglet Championnat remplace son formulaire inactif par un lien vers
  l'espace de l'encadrant (et la connexion).
- `messages/fr.json`, `en.json`, `de.json` : textes publics nouveaux (les noms de clubs restent en français,
  `<ContenuEnFrancais />`).
- `src/lib/admin.ts` : libellés du journal ; `src/test/journal.test.ts`.
- `docs/SECURITY.md`, `docs/PRD.md` (glossaire), `docs/ROADMAP.md`, `TASKS.md`.

## Données

Migration non destructive : uniquement des créations, plus une ligne de barème et une édition.

- `genie_edition` : `id`, `numero` (unique), `annee_scolaire` (unique, « 2026-2027 », sert d'adresse publique),
  `inscriptions_du`, `inscriptions_au` (dates, nulles tant que l'édition n'est pas planifiée), `coup_envoi`
  (horodatage), `close_le`, `champion_club_id`, `version` (contrôle de version), `cree_par`, `cree_le`.
  Une seule édition ouverte à la fois : vérifié au service, sous verrou de la table des éditions.
- `genie_inscription` : `id`, `edition_id`, `club_id` (unique avec l'édition), `etat` (`brouillon`, `envoyee`,
  `validee`, `a_corriger`), `commune`, `chef_nom`, `chef_prenom`, `chef_telephone`, `chef_email`, `attestee_le`,
  `envoyee_le`, `envoyee_par`, `decide_le`, `decide_par`, `motif`, `version`.
- `genie_participant` : `inscription_id`, `edition_id`, `eleve_id`, `bloc` (`titulaire`, `remplacant`), `rang`,
  `contact` (facultatif). Unique (`edition_id`, `eleve_id`) : un élève n'est inscrit qu'une fois par édition.
- `genie_encadrant` : `inscription_id`, `encadreur_id`, `rang`.
- `genie_rencontre` : `id`, `edition_id`, `etape` (`prefectorale`, `communale`, `inspectorale`, `regionale`, puis
  `quart`, `demi`, `finale` pour la nationale : une seule colonne plutôt qu'une phase et un tour), `groupe`, `dre_code`
  (celle des deux clubs, nulle en nationale, contrainte en base), `joue_le`, `club_a_id`, `club_b_id`, `points_a`,
  `points_b`, `gagnant_id`, `saisie_par`, `version`. Contrainte : clubs différents, gagnant parmi eux.
- `genie_qualification` : `edition_id`, `etape`, `club_id`, `dre_code`, `motif`, `par`, `le` : qualifié sans
  rencontre.
- `genie_prime` : `id`, `edition_id`, `eleve_id`, `distinction`, `rang`.

Étapes de qualification, dans l'ordre : préfectorale, communale, inspectorale, régionale, puis quart, demie et finale
de la nationale. Un club joue une étape s'il a gagné une rencontre de l'étape précédente ou s'il y est qualifié sans
rencontre ; la première étape demande une inscription validée.

## API / interfaces

Encadrant (`/api/mon-club/genie-imhotep`, encadrant rattaché et actif) :

| Méthode et chemin | Rôle                                                                           |
| ----------------- | ------------------------------------------------------------------------------ |
| `GET /`           | Édition ouverte (ou la dernière), fiche du club, membres et encadrants choisis |
| `PUT /`           | Enregistre le brouillon, version contrôlée                                     |
| `POST /envoyer`   | Vérifie la fiche complète et l'envoie                                          |

Admin (`/api/admin/genie-imhotep`) :

| Méthode et chemin                                                          | Droit                           |
| -------------------------------------------------------------------------- | ------------------------------- |
| `GET /editions`, `GET /editions/{id}`                                      | consulter                       |
| `POST /editions`, `PATCH /editions/{id}`                                   | créer, modifier (national)      |
| `POST /editions/{id}/clore`                                                | modifier (national)             |
| `GET /editions/{id}/inscriptions`, `GET …/{insc}`                          | consulter (périmètre DRE)       |
| `POST /inscriptions/{id}/valider`, `…/renvoyer`                            | approuver (périmètre DRE)       |
| `GET /editions/{id}/export.csv`                                            | exporter (périmètre DRE)        |
| `GET /editions/{id}/resultats`                                             | consulter (périmètre DRE)       |
| `POST /editions/{id}/rencontres`, `PATCH/DELETE /rencontres/{id}?version=` | modifier                        |
| `POST /editions/{id}/qualifications`, `DELETE /qualifications/{id}`        | modifier                        |
| `GET/POST /editions/{id}/primes`, `DELETE /primes/{id}`                    | consulter ; modifier (national) |

Rencontres et qualifications se saisissent une fois les inscriptions closes et le coup d'envoi passé (409 avant).
Le `POST` d'un primé ne renvoie rien (204) : le nom de l'élève ne se lit qu'avec `consulter`. Un primé anonyme
(opposé aux classements, compte effacé) arrive au public sans pseudonyme ni club ; le site écrit « Un élève de
<établissement> » dans la langue de la page.

Public (`/api/genie-imhotep`) : `GET /editions`, `GET /editions/{annee}` (clubs validés, rencontres par phase,
champion, primés). Pas de cache : le middleware de l'API interdit tout cache hors des photos publiques (écart
noté au second temps).

Journal : `genie_edition_creee`, `genie_edition_modifiee`, `genie_edition_close`, `genie_inscription_envoyee`,
`genie_inscription_validee`, `genie_inscription_renvoyee`, `genie_rencontre_saisie`, `genie_rencontre_corrigee`,
`genie_rencontre_supprimee`, `genie_qualification_ajoutee`, `genie_qualification_retiree`, `genie_prime_ajoute`,
`genie_prime_retire`, `genie_export`. Détails : identifiants et états, jamais de nom ni de contact.

Notifications aux encadrants du club : inscription validée, inscription renvoyée (avec le motif).

## Dépendances

Aucune nouvelle bibliothèque.

## Sécurité

- Droits vérifiés sur chaque route, pour la ressource (ADR-0003) : rattachement actif pour l'encadrant ; droit et
  périmètre DRE pour l'admin (une inscription ou une rencontre d'une autre DRE répond 404) ; nationale, éditions et
  primés au niveau national.
- Données de mineurs : noms et contacts lus seulement par les encadrants du club et les collaborateurs habilités, sous
  double authentification ; contact de l'élève facultatif ; export journalisé et neutralisé contre les formules
  (`exports.neutraliser`). À déclarer à l'IPDCP avec la fiche d'adhésion (Q9).
- Public : schémas dédiés, sans identifiant de compte ; primé montré par pseudonyme, ou « Un élève de
  <établissement> » s'il s'est opposé aux classements ou si son compte est effacé.
- Nom, prénoms et classe toujours relus depuis le compte : une valeur envoyée par le navigateur est ignorée.
- Points : clé unique par versement (`genie:{edition}:champion:{n}`) et verrou de l'édition : jamais deux fois.

## Tests

En TDD (parties critiques de `docs/TESTING.md` : droits, données de mineurs, points) :

- `test_genie_inscriptions.py` : création et envoi, règles de la fiche (6 titulaires, 0 à 6 remplaçants, 1 à 3
  encadrants, membres du club, un élève par édition), dates d'ouverture et de clôture, second encadrant, conflit de
  version, validation et renvoi, notification, périmètre DRE, double authentification, export, journal.
- `test_genie_resultats.py` : rencontre valide, qualification, égalité, exempté, périmètre DRE et nationale, correction
  bloquée par la phase suivante, champion et +200 points, correction de la finale, édition close.
- `test_genie_public.py` : aucune donnée personnelle dans les réponses publiques, primés et opposition, édition sans
  résultat.
- Site (Vitest) : fiche d'inscription (choix des membres, compteurs, envoi), formulaire de rencontre, résultats publics.
- Navigateur : parcours de l'encadrant, validation, saisie d'une phase, page publique.

## Risques

- **Gros module** : livré en deux temps, chacun commité et testé : d'abord éditions et inscriptions (tâches 1 à 7),
  puis résultats, points, primés et pages publiques (tâches 8 à 13).
- **Format du championnat** qui change d'une édition à l'autre (4 phases en 2025-2026, 5 aujourd'hui) : les phases sont
  une liste dans le code. En changer demandera une petite spec.
- **Commune** : le référentiel n'a que la préfecture. La commune est saisie par l'encadrant, pour cette fiche.
- **Contacts de mineurs** : à faire valider par le juriste avant les données réelles, comme la fiche d'adhésion.
