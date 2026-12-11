# Plan — 074

## Modèle et migration

- `version_contenu.par_equipe` (booléen, faux par défaut) : vrai pour un **brouillon de l'équipe**, une version
  `travail` créée par un modérateur sur un contenu retiré. Ce brouillon n'occupe pas `contenu.version_travail_id`
  (la place de l'auteur) : aucune vue de l'auteur ne le lit.
- Migration `ADD COLUMN par_equipe boolean NOT NULL DEFAULT false` ; compatible avec la version précédente de l'API
  (elle ignore la colonne ; seul effet pendant un retour arrière : l'auteur d'un contenu retiré avec brouillon de
  l'équipe verrait ce brouillon comme dernière version).

## API (`backend/app/moderation/`)

- `service.py`
  - `version_visible_auteur` : la « dernière version » d'un contenu retiré ignore les brouillons de l'équipe.
  - `ouvrir_travail` : quand l'auteur reprend un contenu retiré, un brouillon de l'équipe passe à `retiree`
    (abandonné).
- Nouveau `retires.py` (actions de l'équipe sur un contenu retiré) :
  - `_retire(db, acces, id, version)` : `a_decider` (droits, DRE, pas son propre contenu, verrou de version), puis
    état `depublie` exigé (409 sinon).
  - `ouvrir_brouillon(db, contenu)` (et `service.brouillon_de`, pour éviter un import circulaire) : le brouillon existant, ou une copie de la
    version retirée (`service.version_retiree` : celle de la dernière décision « retirer du site », texte et
    photos), marquée `par_equipe`, sans toucher `version_travail_id`.
  - `modifier(db, acces, id, entree, ip)` : articles et actualités seulement, pas d'auteur en train de retravailler
    (409) ; champs validés par `ChampsArticle`, axe par `verifier_axe` ; journal `<type>_modifie_par_equipe`.
  - `abandonner(db, acces, id, version, ip)` : le brouillon passe à `retiree`.
  - `republier(db, acces, id, version, ip)` : refus si l'auteur retravaille ; la source est le brouillon ou une copie
    de la version retirée ; elle devient la version de travail `soumise`, puis `decisions.mettre_en_ligne` avec
    `republication=True` (notification « est de nouveau en ligne », « avec des modifications de l'équipe » si
    brouillon ; journal `<type>_republie`). Les crochets du type (agenda, forums) et les refus (auteur suspendu)
    s'appliquent ; aucun point (première publication déjà passée).
  - `renvoyer(db, acces, id, version, motif, ip)` : type corrigeable (409 sinon), motif suffisant ; la version de
    l'auteur en cours, sinon le brouillon, sinon une copie de la version retirée devient la version de travail à
    l'état `a_corriger` ; contenu `a_corriger` ; décision `corriger` et notification comme `demander_correction`.
- `decisions.py`
  - `mettre_en_ligne(..., republication=False, par_equipe=False)` : titre d'avis et type de journal propres.
  - `apercu` : pour un contenu retiré avec brouillon, `soumise` et `photos_soumises` sont celles du brouillon ;
    nouveaux champs `brouillon_equipe`, `republication_possible`, `renvoi_possible`, `edition_possible`.
  - `photos_modifiables` : aussi pour un article ou une actualité retirés sans version de l'auteur en cours.
- `photos_equipe.py` : sur un contenu retiré, la photo va dans le brouillon (ouvert au besoin), sans publication ni
  notification.
- `photos.py` : `lire_pour_moderateur` accepte aussi une photo du brouillon de l'équipe.
- `router.py` : `PUT /{id}/brouillon`, `DELETE /{id}/brouillon?version=`, `POST /{id}/republier`,
  `POST /{id}/renvoyer` (motif), avec le droit `moderation:approuver`. `schemas.py` : entrées et champs de
  l'aperçu.

## Site

- `src/lib/api/client.ts` : quatre fonctions ; types régénérés.
- `src/routes/_connecte/admin/moderation.tsx` : sur un contenu retiré, boutons « Modifier », « Republier »,
  « Renvoyer pour correction » ; formulaire du brouillon (titre, chapô, texte, axe, club affiché) dans un dialogue ;
  bandeau « Brouillon de l'équipe, pas encore en ligne » et « Abandonner les modifications » ; galerie de photos
  modifiable sur le brouillon ; textes des dialogues de confirmation.
- `src/lib/admin.ts` : libellés du journal (`*_republie`, `*_modifie_par_equipe`, `*_brouillon_abandonne`).

## Tests

- `backend/tests/test_moderation_retires.py` : chaque critère et cas limite de la spec (points inchangés,
  notifications, adresse et date, brouillon invisible de l'auteur et du public, photos, renvoi, abandon, droits, DRE,
  propre contenu, concurrence de version, auteur qui reprend, auteur suspendu, types non corrigeables, événement
  passé), test de la migration.
- Vitest : les boutons selon l'état, le type et les droits.

## Documents

- ADR-0009 (moteur de modération) amendé : brouillon de l'équipe, republication. `docs/RULES.md` inchangé (rien ne
  devient public sans décision d'un modérateur).
