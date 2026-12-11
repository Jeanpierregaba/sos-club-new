# ARCHITECTURE

## Stack technique

Versions installées et vérifiées dans le dépôt le 2026-11-02 (`package.json`, `backend/uv.lock`).

| Couche            | Choix                                                                    |
| ----------------- | ------------------------------------------------------------------------ |
| Site              | TanStack Start, React 19, Vite 8, Tailwind 4, shadcn/Radix, TypeScript   |
| Données côté site | TanStack Query, React Hook Form, Zod                                     |
| API               | FastAPI 0.162, Python 3.14, Pydantic, SQLAlchemy 2.1 asynchrone, asyncpg |
| Migrations        | Alembic 1.20                                                             |
| Base de données   | PostgreSQL 18                                                            |
| Paquets           | Bun et `bun.lock` pour le site, uv et `uv.lock` pour l'API               |
| Tests             | Vitest, pytest ; Playwright via MCP pour les parcours                    |
| Qualité           | ESLint et Prettier, Ruff                                                 |

## Modèles de données

Noms métier en français, sans accent (voir AGENTS.md). Identifiants en UUID, dates en UTC.

```mermaid
erDiagram
  utilisateur ||--o{ session : ouvre
  utilisateur ||--o| eleve : "profil (spec 017)"
  etablissement ||--o{ eleve : scolarise
  utilisateur ||--o{ adhesion : "élève, une en cours (spec 020)"
  club ||--o{ adhesion : regroupe
  encadreur ||--o{ rattachement : "plusieurs clubs (Q16)"
  club ||--o{ rattachement : encadre
  dre ||--o{ iesg : regroupe
  iesg ||--o{ etablissement : regroupe
  etablissement ||--o{ club : accueille
  club ||--o{ club_axe : classe
  axe ||--o{ club_axe : classe
  club ||--o{ club_passation : "transmet la présidence"
  dre ||--o{ collaborateur : "périmètre"
  axe ||--o{ article : classe
  axe ||--o{ video : classe
  axe ||--o{ quiz : classe
  axe ||--o{ ressource : classe
  club ||--o{ article : publie
  utilisateur ||--o{ article : redige
  article ||--o{ commentaire : recoit
  utilisateur ||--o{ commentaire : ecrit
  club ||--o{ evenement : organise
  dre ||--o{ evenement : accueille
  quiz ||--o{ question : contient
  question ||--o{ choix : propose
  quiz ||--o{ tentative : "passé via"
  utilisateur ||--o{ tentative : passe
  tentative ||--o{ reponse : contient
  utilisateur ||--o{ mouvement_points : "gagne (élève, encadreur)"
  club ||--o{ mouvement_points : gagne
  bareme ||--o{ mouvement_points : "fixe le montant"
  semestre ||--o{ mouvement_points : "classe"
  badge ||--o{ badge_attribue : "attribué via"
  utilisateur ||--o{ badge_attribue : recoit
  utilisateur ||--o{ notification : recoit
  utilisateur ||--o{ contenu : "rédige (spec 023)"
  contenu ||--o{ version_contenu : "versions"
  contenu ||--o{ decision_moderation : "décisions"
  contenu ||--o{ photo : "photos (spec 024)"
  version_contenu ||--o{ version_photo : "placement"
  photo ||--o{ version_photo : "utilisée par"
```

Champs structurants :

- `utilisateur` : `role` (eleve, encadreur, admin, visiteur), `identifiant` unique, `email` unique
  facultatif pour l'élève et obligatoire pour les autres, `telephone`, `prenom`, `nom`,
  `mot_de_passe_hash`, `statut`, `consentement_le`, `email_confirme_le` (visiteur, spec 030).
  Spec 063 : `statut` vaut aussi `effacement` (suppression demandée, `effacement_prevu_le` à J+30 ; le compte ne
  peut que se garder) puis `efface` (`efface_le`) ; un compte effacé garde sa ligne, ses données personnelles sont
  réécrites par `comptes/effacement.py` (nom, contacts, fiches, pseudonyme, cartes, certificats, classements figés).
  **Toute nouvelle colonne de donnée personnelle doit y être ajoutée, avec son test dans `test_effacement.py`.**
  `masquer_des_classements` : opposition, absent des classements publics.
- `dre`, `iesg`, `etablissement` (spec 016) : le découpage scolaire. Une DRE a un `code` stable (clé
  primaire, aussi utilisée par `collaborateur.perimetre_dre`) ; IESG et établissements ont un UUID.
  La DRE d'un établissement se déduit de son IESG. Chaque table a un `nom_normalise` (sans accents ni
  majuscules) qui porte l'unicité dans le parent, un statut actif ou inactif (`propose` en plus pour un
  établissement) et une `version` pour le verrou optimiste. Rien ne se supprime.
- `axe` (spec 016) : les 7 axes d'intervention (Q1), avec un `code` stable, un `libelle`, une
  `description` courte et un `ordre`.
- `club` (spec 019) : demande de création puis club officiel d'un établissement. `etablissement_id`,
  `nom` (officiel, unique après normalisation dans l'établissement), `nom_normalise`, `description`
  courte (facultative, bornée), `demandeur_id`, `president_id` (le gestionnaire courant, nul tant que
  la demande est en attente), `encadreurs_associes` (JSON borné, à titre déclaratif pour la vérification,
  aucun compte ni rattachement), `etat` (en_attente, actif, refuse), `motif_refus` (obligatoire en
  cas de refus, CHECK), `demande_le`, `decide_le`, `decide_par`, `actif_le`, `version` (verrou
  optimiste). Un seul club actif par établissement (index partiel unique). Voir aussi `club_axe`.
- `club_axe` (spec 019) : jusqu'à 3 axes privilégiés par club, jointure `club_id` + code de l'axe.
- `club_passation` : l'historique des présidences. Depuis la spec 053, un encadrant actif du club désigne le
  président avec effet immédiat (l'équipe si le club n'en a aucun) et la ligne naît `validee` ; les lignes et
  états d'attente d'avant restent pour l'historique. Le rôle des comptes ne change jamais.
- `poste_bureau` (spec 053, ADR-0016) : les postes du bureau, privés. `club_id`, `adhesion_id`, `poste`,
  `attribue_*`, `retire_*` ; un titulaire par poste et un poste par élève en cours (index uniques partiels).
- `adhesion` (spec 020) : l'affiliation d'un élève. `eleve_id`, `club_id`, `etat`
  (en_attente_validation, active, refusee, retiree), `decide_*` (un encadrant du club, ou l'équipe quand le
  club n'a aucun encadrant actif, spec 053), `motif_refus` (obligatoire au refus), `retire_*`, `motif_retrait`,
  `version`. Une seule adhésion en cours par élève, tous clubs confondus (index unique partiel) ; une nouvelle
  demande crée une nouvelle ligne, l'historique reste.
- `rattachement` (spec 020) : le lien d'un encadrant à un club, mêmes états au masculin (`actif`, `refuse`,
  `retire`). `supplementaire` : l'encadrant avait déjà un club actif ; recalculé sous verrou à la décision,
  seule l'équipe nationale le valide (Q16). Une seule demande en cours par encadrant et par club.
- `defi_question` (spec 021) : la banque du défi du jour de l'accueil. `ordre` unique (rang dans la
  rotation), `categorie`, `question`, `options` (JSONB, 2 à 4 libellés), `bonne_reponse` (index, contrôlé par la
  base), `explication`, `actif`. Le défi du jour est la question active de rang (numéro du jour de Lomé modulo
  leur nombre) ; un élève connecté reçoit la sienne, décalée selon son identifiant et jamais égale à la
  publique (spec 022) ; la réponse ne part qu'avec la correction. Remplie par `app.jeux.banque_initiale` (seeds, ou
  `python -m app.jeux.banque_initiale` en prod, qui charge les questions désactivées jusqu'à leur relecture) ; pas encore d'écran admin (R9).
- `defi_reponse` (spec 022) : la réponse comptée d'un élève au défi du jour, une par élève et par jour
  (contrainte unique). `defi_id`, `jour` (date de Lomé), `choix`, `correcte`, `mouvement_id` (le crédit de
  +20, nul pour une réponse fausse). La correction suivante du même jour renvoie cette réponse, sans crédit.
- `article` : `type` (activite, magazine, parole_eleve), `titre`, `contenu` en texte simple, `axe_id`,
  `club_id` facultatif, `auteur_id`, `photo`, `statut` (brouillon, soumis, publie, rejete),
  `motif_rejet`, `modere_par`, `publie_le`.
- `evenement` : `titre`, `type` (sensibilisation, nettoyage, depistage, defi), `debut`, `fin`, `lieu`,
  `dre_code`, `club_id` facultatif.
- `video` : `titre`, `youtube_id`, `axe_id`.
- `ressource` (spec 028) : la bibliothèque. `titre`, `description`, `categorie` (magazine, guide, fiche,
  affiche, fascicule), `axe_code` facultatif, `parution` (magazine), `etat` (brouillon, publie, depublie ;
  « soumis » retiré par la spec 073), `contributeurs`, `validateur_nom` et `validateur_qualite` (jamais renvoyés
  par l'API depuis la spec 073 ; une publication y écrit une valeur neutre pour l'API précédente), `fichier_cle`, `fichier_octets`, `pages`,
  `couverture_grande` et `couverture_vignette` (clés du stockage, ADR-0010), `telechargements` (simple
  compteur, sans donnée sur la personne), `deja_publiee` (interdit la suppression).
- `quiz` (spec 027) : `titre`, `description`, `axe_code`, `etat` (brouillon, soumis, publie, depublie),
  `contenu_de_test`, `contributeurs` (créé, modifié ou soumis par : aucun ne peut publier), `validateur_nom` et
  `validateur_qualite` (validation médicale nommée, Q11). `question_quiz` : `enonce`, `choix` (2 à 4),
  `bonne_reponse`, `explication` (équipe seulement), `active` (une question déjà tirée se désactive, ne
  s'efface pas). `parametres_quiz` : versions des paramètres du parcours « jeux ».
- Vies quotidiennes (spec 048) : pas de table ; `quiz/vies.py` les compte à partir de `tentative_quiz` (7 par jour, parties
  terminées non réussies du jour, plus une par partie en cours), contrôlées au lancement sous le verrou du joueur.
- `tentative_quiz` (spec 027) : `quiz_id`, `joueur_id`, `parametres_id`, `essai` (mode test, effacé à la fin),
  `etat`, `jour`, `score`, `reussie`, `mouvement_id` ; une seule en cours par joueur et par quiz.
  `reponse_quiz` : `rang`, `question_id`, `ordre_choix` (permutation), `envoyee_le`, `repondue_le`, `choix`,
  `correcte`.
- `eleve` (spec 017) : le profil d'un compte élève, lié un à un à `utilisateur`. `pseudonyme` (seule
  identité publique, Q20) et `pseudonyme_normalise` unique (sans accents, majuscules, espaces ni
  ponctuation), `classe`, `etablissement_id`, `charte_version`,
  `fiche_avant_le` (spec 053 : après cette date, une fiche incomplète restreint le compte). Le prénom et le nom restent dans
  `utilisateur` et ne sortent pas de l'espace admin.
- `encadreur` (spec 018) : le profil d'un compte encadrant, lié un à un à `utilisateur`. `etablissement_id`,
  `fonction` (et `fonction_precision` pour « autre »), `etat` de la vérification (en_attente, actif, refuse),
  `demande_le`, `decide_le`, `decide_par`, `motif_refus`, `charte_version`. L'état est distinct de
  `utilisateur.statut` (la suspension, qui prime). Seul un encadrant actif passera la dépendance
  `encadreur_actif`, que les clubs et les rattachements (R4, R5) utiliseront.
- `forum`, `forum_message`, `forum_signalement`, `forum_exclusion` (spec 058, ADR-0017) : un forum public et ses messages
  sont des `contenu` (types `forum` et `message_forum`) ; un forum privé et ses messages vivent dans ces tables seules,
  et tout accès passe par `forums/acces.py`.
- `contenu`, `version_contenu`, `decision_moderation` (spec 023, ADR-0009) : le moteur commun de modération.
  Un commentaire (spec 025) est un `contenu` de type `commentaire`, rattaché à son article par `parent_id`.
  Une `version_contenu` marquée `par_equipe` (spec 074) est le brouillon de l'équipe sur un contenu retiré :
  invisible de l'auteur, publiée seulement à la republication (`moderation/retires.py`).
  Une actualité du club et une proposition de fiche (spec 026) sont des `contenu` rattachés à leur club par
  `club_id`, écrits par le président en place.
  L'en-tête `contenu` porte le `type` (`article` pour l'instant), l'auteur, l'`etat` (brouillon, en_attente,
  a_corriger, refuse, publie, depublie), `version_publiee_id` (seule source de ce qui est en ligne),
  `version_travail_id`, l'`adresse` publique (fixée à la première approbation), l'axe et `afficher_club` de la
  version en ligne, `dre_code` (copiée à la soumission, périmètre de la file) et `club_beneficiaire_id` (club de
  l'élève affilié à la première approbation, qui reçoit la moitié de ses points, spec 034). Les champs du type vivent dans
  `version_contenu.donnees` (JSONB, validés par le schéma du type à chaque écriture) ; une version soumise ne
  change plus. Chaque décision (approuver, corriger, refuser, depublier) a sa ligne, motif obligatoire sauf
  pour approuver.
- `photo`, `version_photo` (spec 024, ADR-0010) : une photo est un fichier attesté par son auteur (`attestation`,
  `attestee_le`), rangé sur le disque sous deux clés (`cle_grande`, `cle_vignette`, WebP sans métadonnées) ;
  `efface_le` est posé quand ses fichiers sont effacés (90 jours après un refus). Son placement (`legende`,
  `ordre`, `couverture`, une seule par version) appartient à chaque version : une nouvelle version recopie les
  placements de la précédente.
- `notification` (spec 023) : `utilisateur_id`, `type`, `titre`, `message`, `lien`, `lue_le`. Écrite dans la
  transaction de l'événement ; seul son destinataire la lit.
- `mouvement_points` (spec 017, ADR-0004) : `utilisateur_id`, `action` (code du barème), `montant` copié du
  barème au moment du gain, `semestre_id` (nul hors semestre), `cle` unique d'idempotence, `valide_par`,
  `annule_id` (une annulation est une ligne négative), `cree_le`. Spec 034 (ADR-0012) : `club_id` et
  `demi_points_club`, la part du club d'un élève affilié à un club en service, toujours égale au montant en
  demi-points (contrainte `demi_points_club = montant`, index partiel sur `club_id`). Jamais modifié ni
  supprimé. Seule la fonction `points.service.crediter` y écrit.
- `bareme` (spec 017) : une ligne par action et par bénéficiaire (`eleve.bienvenue`, `eleve.quiz_expert`…),
  `montant` réglable, `propose` (montant à valider, Q22), `en_service` (une spec livrée l'écrit déjà),
  `actif`, et depuis la spec 034 `parcours` (certification, jeux, vie) et `sous_compte` (quiz ou étoiles).
  Préremplie avec la grille du PRD.
- `semestre` (spec 017) : `libelle`, `debut`, `fin` (dates de Lomé, UTC+0). Une contrainte d'exclusion
  interdit deux semestres qui se chevauchent ; un semestre commencé ne se modifie plus, sauf pour
  prolonger un semestre en cours.
- `fiche_eleve` (spec 030) : la fiche d'adhésion de l'élève, un pour un avec `eleve` — année scolaire
  posée par le serveur, n° d'adhésion, préfecture, commune, canton, sexe, date et lieu de naissance,
  contact, père et mère, parent ou tuteur responsable, réseaux sociaux, `engagement_le`, `complete_le`.
  Avec `fiche_eleve_axe` (1 à 3 axes) et `fiche_eleve_parcours` (2 années antérieures au plus, texte
  libre). Données personnelles d'un mineur : droit sensible `fiches_eleves:consulter`, lecture journalisée.
- `visiteur` (spec 030) : ville, région, sexe, statut ; `code_confirmation` garde l'empreinte Argon2 du
  code en cours, ses essais et ses envois de l'heure. `encadreur.discipline` s'ajoute (spec 030).

Le référentiel (`dre`, `iesg`, `etablissement`, `axe`) est chargé par la migration `referentiel` depuis
`backend/alembic/donnees/annuaire.json`, puis géré depuis `/admin/referentiel`. Le site lit ses listes
dans l'API (`/api/referentiel/…`) ; `src/lib/togo-dre.ts` ne garde que le dessin de la carte.

## Architecture générale

```mermaid
flowchart LR
  N[Navigateur] -->|pages| S[Site TanStack Start]
  S -->|rendu serveur, cookie transmis| A[API FastAPI]
  N -->|"/api, même origine, cookie"| A
  A --> P[(PostgreSQL)]
  A --> F[(Stockage de fichiers)]
  A --> M[Envoi d'emails]
  N -->|lecture vidéo| Y[YouTube]
```

- **Site** : rendu serveur pour les pages publiques (référencement, affichage rapide sur réseau lent).
  Il n'a aucune logique métier et n'accède jamais à la base (ADR-0002).
- **API** : seule détentrice des données et des règles. Chaque domaine vit dans son dossier sous
  `backend/app/` (`comptes/`, `admin/`, `referentiel/`, `eleves/`, `encadreurs/`, `points/`, `clubs/`, `moderation/`, `articles/`, `commentaires/`, `notifications/`, `fichiers/`, `agenda/`, `mediatheque/`, `quiz/`, `bibliotheque/`, `certification/`),
  avec `router.py` (HTTP), `schemas.py` (Pydantic), `models.py` (SQLAlchemy) et `service.py` (règles).
- **Types partagés** : `backend/openapi.json` est versionné, et `npm run api:types` en génère les types
  TypeScript avec `openapi-typescript`. La CI vérifie que les deux restent à jour.

## Authentification et autorisations

Sessions en base et cookie sécurisé (ADR-0003). Les droits sont contrôlés dans l'API, sur chaque route,
pour la ressource demandée.

| Action                                                                    | Visiteur                                  | Élève                     | Encadrant                 | Admin                                                       |
| ------------------------------------------------------------------------- | ----------------------------------------- | ------------------------- | ------------------------- | ----------------------------------------------------------- |
| Lire les contenus publiés                                                 | Oui                                       | Oui                       | Oui                       | Oui                                                         |
| Passer un quiz avec points                                                | Non                                       | Élève actif               | Non (joue sans points)    | Non                                                         |
| Voir son Passeport                                                        | Non                                       | Le sien                   | Non                       | Oui                                                         |
| Soumettre un témoignage                                                   | Non                                       | Oui                       | Non                       | Non                                                         |
| Soumettre une activité, ajouter à l'agenda                                | Non                                       | Non                       | Pour son club             | Oui                                                         |
| Voir la console d'un club                                                 | Non                                       | Non                       | Son club                  | Oui                                                         |
| Retirer un élève, réinitialiser son accès                                 | Non                                       | Non                       | Élèves de son club        | Oui                                                         |
| Commenter                                                                 | Non                                       | Non                       | Oui                       | Oui                                                         |
| Demander à rejoindre un club (spec 020)                                   | Non                                       | Club de son établissement | N'importe quel club actif | Non                                                         |
| Confirmer ou refuser une demande, retirer un membre (spec 020)            | Non                                       | Président de ce club      | Non                       | Non                                                         |
| Voir la liste des membres d'un club (spec 020)                            | Non                                       | Membre ou président       | Clubs où il est rattaché  | Sa DRE                                                      |
| Valider une affiliation ou un rattachement (spec 020)                     | Non                                       | Non                       | Non                       | Sa DRE (national pour un club supplémentaire)               |
| Confirmer le nouveau président d'un club (Q19, spec 020)                  | Non                                       | Non                       | Clubs où il est rattaché  | Non                                                         |
| Jouer à « Quel axe est fait pour toi ? » (spec 021)                       | Non                                       | Élève actif               | Non                       | Non                                                         |
| Jouer à un quiz (spec 027 ; points pour l'élève seulement)                | Visiteur confirmé (spec 030), sans points | Élève actif               | Encadrant vérifié         | Mode test seulement                                         |
| Préparer, soumettre un quiz (spec 027)                                    | Non                                       | Non                       | Non                       | Droits `quiz` créer, modifier, soumettre                    |
| Publier, refuser, dépublier un quiz (spec 027)                            | Non                                       | Non                       | Non                       | Droits `quiz` approuver, dépublier ; jamais son propre quiz |
| Suivre le parcours Génie Imhotep, badges et certificat (spec 029)         | Non                                       | Élève membre (points)     | Non (spec 057)            | Non                                                         |
| Lire la fiche d'adhésion d'un élève (spec 030)                            | Non                                       | La sienne                 | Non                       | Droit `fiches_eleves` consulter, sa DRE, double auth        |
| Télécharger le PDF d'un certificat (spec 029)                             | Non                                       | Son certificat seulement  | Son certificat seulement  | Non                                                         |
| Vérifier un certificat par son numéro (spec 029)                          | Oui                                       | Oui                       | Oui                       | Oui                                                         |
| Régler les badges, révoquer ou réémettre un certificat (spec 029)         | Non                                       | Non                       | Non                       | Droits `quiz` approuver (règles), dépublier (certificats)   |
| Lire et télécharger une ressource publiée (spec 028)                      | Oui                                       | Oui                       | Oui                       | Oui (et relire avant publication)                           |
| Préparer une ressource, reprendre une dépubliée (specs 028, 073)          | Non                                       | Non                       | Non                       | Droits `bibliotheque` créer, modifier                       |
| Publier, dépublier une ressource (specs 028, 073)                         | Non                                       | Non                       | Non                       | Droits `bibliotheque` approuver, dépublier ; même la sienne |
| Répondre au défi du jour, voir le podium des clubs (spec 021)             | Oui                                       | Oui                       | Oui                       | Oui                                                         |
| Gagner des points au défi du jour (spec 022)                              | Non                                       | Élève actif, 1 fois/jour  | Non                       | Non                                                         |
| Modérer, publier vidéos et documents, valider un club, attribuer un badge | Non                                       | Non                       | Non                       | Oui                                                         |

Un élève ne peut ni voir les coordonnées d'un autre utilisateur, ni être contacté par un autre
utilisateur. Sur les pages publiques, un élève apparaît par son pseudonyme et le nom de son club.

## Intégrations externes

| Service        | Usage                                   | Clé    | Coût et limite                                | État                                     |
| -------------- | --------------------------------------- | ------ | --------------------------------------------- | ---------------------------------------- |
| YouTube        | Lecture des capsules (mode sans cookie) | Aucune | Gratuit ; dépend de la chaîne SOS DOCTEUR TV  | Q11                                      |
| Envoi d'emails | Invitations, avis, codes des visiteurs  | Oui    | Brevo gratuit : ~300 e-mails/jour, à vérifier | SMTP, gabarit `app/courriel/` (spec 030) |
| Stockage S3    | Photos et PDF (ADR-0005)                | Oui    | Au volume                                     | Fournisseur à choisir (Q10)              |

## Environnements et déploiement

- **Local** : `docker-compose.yml` pour PostgreSQL, site sur le port 3000, API sur le port 8000 ;
  commandes dans `AGENTS.md`.
- **Préproduction et production** : un seul VPS, un projet Docker Compose et une base par environnement, derrière un
  même proxy Caddy qui sert le site et oriente `/api` vers l'API (ADR-0006, ADR-0007). `develop` déploie la preprod,
  `main` la prod. Procédure complète : `deploy/README.md`.
- **Migrations** : `alembic upgrade head` au déploiement, après une sauvegarde, avant le démarrage de la nouvelle API.
- **Retour arrière** : automatique si les nouveaux conteneurs ne démarrent pas, ou par le workflow lancé à la main
  avec un SHA. Les migrations doivent rester compatibles avec la version précédente.
- **Sauvegardes** : `pg_dump` quotidien, gardé 14 jours sur le VPS. La copie chiffrée hors du serveur reste à mettre en
  place avant l'ouverture.
- **Secrets** : un fichier par environnement sur le VPS, en droits `600`, jamais dans le dépôt. GitHub ne connaît que
  l'accès SSH.

## Observabilité

- Logs structurés de l'API, sans mot de passe ni donnée personnelle d'élève.
- `GET /health` vérifie la base ; un service externe de surveillance l'interroge en production.
- Suivi d'erreurs : à choisir dans la spec 002, sans envoyer de données d'élèves à un tiers.
- Mesure d'audience : interne à l'API, sans cookie ni tiers ([ADR-0014](decisions/0014-mesure-d-audience-interne-et-anonyme.md), spec 051).
- `src/lib/error-capture.ts` et `src/lib/error-page.ts` gèrent déjà les erreurs de rendu du site.

## Choix techniques

- [ADR-0001](decisions/0001-backend-fastapi-postgresql.md) — FastAPI, SQLAlchemy asynchrone, Alembic, uv, PostgreSQL 18
- [ADR-0002](decisions/0002-site-rendu-serveur-et-api-unique.md) — Le site reste en TanStack Start, l'API détient seule les données et les règles
- [ADR-0003](decisions/0003-sessions-en-base-et-identifiant-eleve.md) — Sessions en base, cookie sécurisé, élève sans email obligatoire (proposé)
- [ADR-0004](decisions/0004-journal-de-points-et-quiz-cote-serveur.md) — Journal de points immuable, quiz arbitré par le serveur (proposé)
- [ADR-0005](decisions/0005-videos-youtube-et-fichiers-s3.md) — Vidéos sur YouTube, photos et PDF en stockage S3 (proposé)
- [ADR-0006](decisions/0006-site-et-api-sur-la-meme-origine.md) — Site et API sur la même origine, API sous `/api`
- [ADR-0007](decisions/0007-deploiement-vps-docker-compose.md) — VPS unique, Docker Compose, Caddy et images GHCR

## Points d'attention

Issus du stress-test du 2026-11-02. Les risques bloquants sont traités dans le PRD ou les ADR ; ceux-ci
restent à surveiller.

**Bloquants avant l'ouverture**

- **Données de mineurs** : aucune donnée réelle avant le récépissé de l'IPDCP et l'avis d'un juriste
  sur le consentement (Q8, Q9). L'analyse de la loi ici n'est pas un avis juridique.
- **Contenus de santé** : pas de quiz ni de ressource publiés sans validation nommée (Q11). Sans contenus, les
  specs 009 à 011 seront techniquement prêtes, mais inutilisables.
- **Écarts Q1 et Q2** : ils touchent tout le classement et le classement des contenus. À trancher avant
  les specs 003 et 006, même si les tables de référence limitent le coût d'un changement.

**Importants**

- **Triche aux quiz** : un chrono serveur empêche de dépasser le temps, pas de se faire aider, ni de
  relever les réponses à force de reprises. Acceptable pour des points, insuffisant pour des lots en
  argent : d'où le concours hors MVP.
- **Gonflement des scores** : faux élèves (+50) et commentaires vides (+10) restent possibles dans les
  limites prévues. Tout est tracé dans le journal et annulable. Les classements publics gardent donc le
  risque d'une contestation par un club.
- **Règle des 3 encadrants** : elle vaut à l'enregistrement. Après une mutation, le club passe sous 3
  encadrants : il reste actif, l'admin le voit, et un remplaçant est invité. Un dernier encadrant qui part
  laisse un club sans gestionnaire : l'admin le suspend.
- **Modération** : tout passe par une petite équipe. Avec 844 clubs, le volume peut dépasser sa capacité :
  à suivre avec le critère des 48 heures.
- **Photos d'élèves** : le retrait de consentement doit dépublier l'article. Les métadonnées, dont la
  position GPS, sont retirées à l'envoi.
- **Quiz sur réseau lent** : une tolérance de 2 secondes peut rester insuffisante en 2G. Une coupure
  compte la question comme ratée, l'élève peut reprendre le quiz.
- **Pic de charge** : une classe entière, ou un concours, peut se connecter à la même heure ; le hachage
  Argon2 consomme de la mémoire à chaque connexion. À tester avant l'ouverture sur le serveur retenu.
- **Mises à jour Python** : Python 3.14 est récent, chaque dépendance doit fournir des paquets compatibles.

**Mineurs**

- Égalités au classement : le premier à atteindre le score passe devant.
- Heure : le Togo est en UTC toute l'année, les dates sont stockées en UTC et affichées sans ambiguïté.
- Fin d'année scolaire : pas de remise à zéro ni de saisons dans le MVP.
- Élève qui quitte son club : ses points restent les siens, ceux déjà acquis par le club restent au club.

**Sur-conception écartée** : file de tâches, cache, WebSocket, microservices et Redis ne sont pas prévus.
Un seul PostgreSQL suffit à plusieurs dizaines de milliers de comptes.
