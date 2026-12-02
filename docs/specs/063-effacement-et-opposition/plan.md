# 063 — Plan technique

## Approche

Un nouveau module `backend/app/comptes/effacement.py` porte trois opérations, dans une transaction et sous le verrou
du compte : `demander` (l'intéressé), `annuler` (l'intéressé, à la reconnexion) et `effacer` (la tâche quotidienne
ou l'équipe). L'effacement **réécrit** les lignes au lieu de les supprimer : les clés étrangères du registre des
points, du journal, des contenus et des décisions restent valides, et aucune migration destructive n'est nécessaire
(`docs/RULES.md`). Les signatures publiques lisent déjà le compte à chaque requête : un compte effacé donne
« Ancien membre » à un seul endroit (`articles/signature`), sans toucher aux contenus.

Le délai de 30 jours se tient par une date (`effacement_prevu_le`) et une tâche quotidienne
`python -m app.comptes.effacement`, sur le modèle des échéances des clubs (`deploy/README.md`, étape 8 bis).
L'opposition est un simple booléen lu par les requêtes des classements publics.

## Fichiers touchés

API
- `backend/app/comptes/models.py` : `StatutCompte.effacement` (délai) et `StatutCompte.efface` ; colonnes
  `effacement_prevu_le`, `efface_le` ; contrainte `email_obligatoire_sauf_eleve` élargie aux comptes effacés.
- `backend/app/comptes/effacement.py` (nouveau) : `demander`, `annuler`, `effacer`, `effacer_les_echus` et le
  `__main__` de la tâche quotidienne ; inventaire des champs effacés, table par table.
- `backend/app/comptes/router.py` : `POST /api/comptes/effacement` (mot de passe), `DELETE /api/comptes/effacement`
  (garder le compte) ; `GET /api/comptes/moi` renvoie `effacement_prevu_le` ; `PATCH /api/comptes/classements`.
- `backend/app/comptes/service.py` (connexion) : un compte effacé répond comme un compte inconnu ; un compte en
  délai se connecte avec une session limitée au profil et à l'annulation.
- `backend/app/admin/inscrits.py` et `router.py` : `POST /api/admin/inscrits/{id}/effacer` (droit « Inscrits :
  Modifier », double authentification, périmètre DRE, motif ≥ 10).
- `backend/app/articles/signature.py` (ou l'endroit qui construit `Signature`) : profil `ancien_membre`.
- `backend/app/forums/vues.py`, `backend/app/rapports/…` : même signature pour les messages et les rapports.
- `backend/app/cartes/verification.py`, `backend/app/certification/verification.py` : « plus valide » pour un
  compte effacé.
- `backend/app/points/classements.py` : exclure `masquer_des_classements` des listes publiques ; le rang personnel
  reste calculé sur toute la base.
- `backend/app/comptes/models.py` : `masquer_des_classements` sur `utilisateur` (booléen, faux par défaut) : les
  classements joignent déjà cette table.
- `backend/app/clubs/affiliations.py` : `recalculer_clubs_du_membre` appelé à la demande, à l'annulation et à
  l'effacement ; les requêtes d'effectifs ignorent déjà les statuts autres qu'`actif`, la demande en cours y est
  ajoutée.

Site
- `src/routes/_connecte/mon-espace.tsx` (ou la page du profil) : « Supprimer mon compte » (dialogue, mot de passe),
  case « Ne pas apparaître dans les classements publics ».
- Écran affiché à la connexion pendant le délai : « Ton compte sera effacé le … » + « Garder mon compte ».
- `src/routes/_connecte/admin/inscrits.$id.tsx` : « Effacer le compte » (motif, double authentification).
- `src/lib/articles.ts` (`signer`) : « Ancien membre ».
- Page de confidentialité : effacement, délai, ce qui reste, rotation des sauvegardes.

Docs
- `docs/SECURITY.md` (cocher effacement et opposition), `docs/ARCHITECTURE.md` (statut `efface`),
  `deploy/README.md` (étape 8 quater : la tâche quotidienne), `docs/PRD.md` (droits des personnes).

## Données

Migration Alembic **non destructive** :
- `utilisateur` : `effacement_prevu_le`, `efface_le` (nullables) ; nouvelles valeurs `effacement` et `efface`
  dans la contrainte du statut ; contrainte de l'e-mail recréée
  (`email IS NOT NULL OR role IN ('eleve','invite') OR statut = 'efface'`).
- `utilisateur` : `masquer_des_classements boolean not null default false`.
- Index partiel sur `utilisateur(effacement_prevu_le) WHERE statut = 'effacement'`.

Effacer = mettre à nul ou à une valeur neutre : `prenom`/`nom` « Ancien », « membre » ; `email`, `telephone`
nuls ; `identifiant` `efface-<8 caractères aléatoires>` ; `mot_de_passe_hash` inutilisable ; pseudonyme
`ancien-<8 caractères>` (libère l'ancien) ; colonnes de `fiche_eleve`, `encadreur`, `visiteur` mises à nul ;
suppression des lignes sans valeur d'archive qui portent des données personnelles (`session`, codes de
confirmation, secret de double authentification, notifications du compte), déjà en cascade aujourd'hui.

## API / interfaces

| Route | Qui | Réponses |
|---|---|---|
| `POST /api/comptes/effacement` `{mot_de_passe}` | élève, encadreur, visiteur | 200 `{effacement_prevu_le}`, 403, 409 (président) |
| `DELETE /api/comptes/effacement` | l'intéressé, en délai | 204, 409 (pas de demande) |
| `PATCH /api/comptes/classements` `{masquer}` | élève, encadreur | 200, 403 |
| `POST /api/admin/inscrits/{id}/effacer` `{motif}` | « Inscrits : Modifier », national, double auth | 204, 403, 404, 409, 422 |

Journal : `effacement_demande`, `effacement_annule`, `compte_efface` (par `soi`, `tache` ou `equipe`, avec motif).

## Dépendances

Aucune.

## Sécurité

- Mot de passe exigé pour la demande (une session volée ne suffit pas) ; double authentification pour l'équipe.
- Périmètre DRE vérifié dans l'API pour l'effacement par l'équipe (ADR-0003).
- Le journal d'audit fait exception : il est en ajout seul (ADR-0008), donc les entrées passées dont la personne
  est l'auteur gardent leur libellé (prénom, nom, identifiant). Les nouvelles entrées de la personne sur ses propres
  données (demande, annulation, opposition) n'ont pas de libellé d'auteur ; `compte_efface` ne garde que `par` et le
  motif. Base : sécurité et traçabilité des actions ; durée de conservation à fixer avec le juriste.
- Les essais de mot de passe de la demande partagent la limite de la connexion (429 au-delà).
- Pendant le délai, le profil n'apparaît plus en public : signature « Ancien membre » sur articles et commentaires,
  titulaire anonyme sur la vérification d'un certificat, « Lauréat anonyme » au palmarès (aussi pour un opposant).
- Un compte effacé ne se modifie plus par l'équipe (statut, identité, pseudonyme, mot de passe : 409) ; un compte
  en délai ne se suspend pas, et une demande d'encadreur en délai ne se décide plus.
- Un compte effacé ne peut plus se connecter, ni réinitialiser son mot de passe, ni recevoir d'e-mail.
- `docs/SECURITY.md` : point « Droits d'accès, de rectification, d'opposition et d'effacement ».

## Tests

TDD (données personnelles d'élèves mineurs, `docs/TESTING.md`) :
- un test d'inventaire qui crée un élève avec fiche complète, un encadreur et un visiteur, les efface, puis
  parcourt les colonnes personnelles listées et vérifie qu'aucune valeur d'origine ne reste en base ;
- demande, mauvais mot de passe, président, annulation, double demande, tâche quotidienne idempotente ;
- signatures « Ancien membre » sur article, commentaire, message de forum, rapport ;
- classements : opposant absent du public, rang personnel présent ; effectifs du club recalculés ;
- vérification de carte et de certificat ;
- route de l'équipe : droit, double auth, DRE, motif, collaborateur, déjà effacé.
Site : dialogue de suppression, écran du délai, case d'opposition, bouton de l'équipe (Vitest).

## Risques

- **Oubli d'une colonne personnelle** : le test d'inventaire liste les colonnes par leur nom ; toute nouvelle
  colonne personnelle devra y être ajoutée (rappel dans `ARCHITECTURE.md`).
- **Instantanés de classements clos** (`points/clotures`) : vérifier s'ils copient un nom ; si oui, l'effacement
  les réécrit aussi.
- **Photos publiées montrant l'élève** : restent en ligne (décision « contenus gardés ») ; l'élève peut les retirer
  avant de demander l'effacement. À dire sur la page de confidentialité.
- **Tâche quotidienne absente du VPS** : sans la ligne cron, les comptes restent en délai indéfiniment (masqués,
  mais pas effacés). L'équipe peut accélérer depuis la fiche.
