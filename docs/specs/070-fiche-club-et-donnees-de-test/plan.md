# 070 — Plan technique

## Approche

Deux parties indépendantes, livrées l'une après l'autre.

**A. Retrait des données de test.** Une commande Python, `app.retirer_donnees_de_test`, s'appuie sur ce qui existe
déjà :

- l'annulation des points (`points.service.annuler`) ;
- l'effacement d'un compte (`comptes.effacement.effacer`, avec `par="equipe"`) ;
- la révocation d'un collaborateur (`admin.collaborateurs.changer_statut` et `reinitialiser_double_auth`) ;
- le recalcul de l'état d'un club (`clubs.activation.recalculer`).

Aucune nouvelle règle métier n'est inventée : la commande enchaîne ces fonctions, dans une transaction, après une
étape à blanc. On ne supprime pas de lignes. Le registre des points et le journal d'audit restent complets, et
l'effacement suit le chemin déjà testé de la spec 063.

**B. Fiche du club.** On garde deux appels séparés, pour que le public et le privé ne se mélangent jamais dans une
même réponse.

1. `GET /api/clubs/{id}` (public, existant) s'enrichit des parties publiques : points, nombre de membres et
   d'encadrants, encadrants (prénom, nom, fonction), événements de l'agenda, forums publics. Aucune donnée d'élève.
2. `GET /api/clubs/{id}/vie` (nouveau, connecté, sans cache) renvoie le bureau, les membres (prénom, nom, classe,
   poste) et les forums privés. Il répond seulement aux membres actifs, au président, aux encadrants rattachés et aux
   collaborateurs « Clubs : consulter » du périmètre. Pour tout autre, il répond 404, comme
   `/{club_id}/membres` aujourd'hui.

La page `/clubs/$id` rend la partie publique côté serveur, comme aujourd'hui. Elle charge la partie membres dans le
navigateur seulement si une session existe. Un 404 affiche la phrase « visible des seuls membres ».

On ne modifie pas `/{club_id}/membres` (pseudonymes, utilisé par « Mon club »). Ce serait mélanger deux usages.

## Fichiers touchés

**A. Retrait**

- `backend/app/retirer_donnees_de_test.py` (créé) : la commande, avec `--appliquer` et `--forcer`. Elle refuse si
  `ENVIRONNEMENT` vaut `preprod` ou `dev` sans `--forcer`.
- `backend/app/points/service.py` : `annuler` accepte un motif. `backend/app/clubs/activation.py` :
  `remettre_en_constitution`. La commande retire elle-même la présidence avant l'effacement, et
  `effacement.py` ne change pas.
- `backend/tests/test_retirer_donnees_de_test.py` (créé).
- `deploy/README.md` (modifié) : la procédure sur le VPS. D'abord l'étape à blanc, puis `--appliquer`, avec la
  sauvegarde de la base avant.

**B. Fiche**

- `backend/app/clubs/schemas.py` : `ClubFiche` gagne `points`, `nombre_membres`, `nombre_encadreurs`, `encadreurs`
  (`EncadreurPublic` : prénom, nom, fonction, **sans id de rattachement ni version**), `evenements` (à venir et
  passés) et `forums` (`ForumDuClub` : id, titre, visibilité, nombre de messages). Nouveaux schémas `VieDuClub`,
  `MembreFiche` (prénom, nom, classe, poste, président) et `BureauFiche`.
- `backend/app/clubs/service.py` : `club_public` complète la fiche ; nouvelle fonction `vie_du_club(db, utilisateur,
club_id)` qui contrôle l'accès puis lit membres, bureau et forums privés.
- `backend/app/clubs/router.py` : route `GET /{club_id}/vie`, déclarée avant `/{club_id}` ou sans conflit.
- `backend/app/agenda/service.py` (ou équivalent) : une fonction `evenements_du_club(db, club_id, limite)` qui
  reprend le filtre public existant (événements publiés seulement).
- `backend/app/forums/vues.py` : une fonction `forums_du_club(db, club_id, prives: bool)` pour les forums ouverts,
  avec leur nombre de messages visibles.
- `backend/tests/test_fiche_club_vie.py` (créé ; `test_fiche_club.py` existe déjà, spec 026).
- `src/routes/clubs.$id.tsx` : nouveaux blocs Chiffres, Encadrants, Activités, Forums, Membres et bureau.
- `src/components/clubs/` : `MembresDuClub.tsx` (bloc connecté), plus de petits composants de liste si la page
  grossit.
- `src/lib/api-types.ts` (régénéré), `messages/fr.json`, `en.json`, `de.json` : textes de la page (`club_…`).
- `src/routes/clubs.$id.test.tsx` ou un test de composant : rendu public sans donnée d'élève, rendu membre.
- `docs/decisions/0022-noms-des-membres-visibles-dans-le-club.md` (créé), `docs/RULES.md` et `docs/PRD.md` (Q20,
  amendés), `docs/ARCHITECTURE.md` si la liste des routes y figure.

## Données

Aucune migration. Les points se lisent dans `mouvement_points` (somme des parts du club, `scores_des_clubs`), les
membres dans `adhesion` + `eleve` + `utilisateur`, le bureau dans `poste_bureau`, les forums dans `forum`.

La commande de retrait **écrit en production**. Elle écrit des lignes d'annulation de points, réécrit les comptes
effacés, révoque un collaborateur et change le nom, la description et l'état d'un club. Ces écritures sont
irréversibles sans sauvegarde. D'où l'étape à blanc par défaut, et la sauvegarde demandée dans `deploy/README.md`
avant `--appliquer`.

## API / interfaces

- `GET /api/clubs/{id}` → `ClubFiche` enrichie. Publique, mise en cache comme aujourd'hui.
- `GET /api/clubs/{id}/vie` → `VieDuClub` `{ bureau: { president, postes[] }, membres[], forums_prives[] }`. Elle
  exige une session (401 sinon) et répond 404 si l'utilisateur n'a pas accès. Sans cache.
- Commande : `uv run python -m app.retirer_donnees_de_test [--appliquer] [--forcer]`. Code de sortie 0 si tout va
  bien, 1 si elle refuse.

## Dépendances

Aucune.

## Sécurité

- **RULES « jamais le nom complet d'un élève en public »** : `ClubFiche` n'a aucun champ d'élève, même pas le
  pseudonyme. Un test vérifie que la réponse publique ne contient ni le prénom, ni le nom, ni la classe d'un membre
  semé.
- **Liste des membres** : la route `/vie` vérifie l'accès sur la ressource demandée (ADR-0003). Les cas sont un
  membre actif, le président ou un encadrant rattaché _de ce club_, ou un collaborateur avec `clubs:consulter` dont
  le périmètre couvre la DRE du club. Tout autre reçoit 404, sans distinguer « pas de liste » de « pas le droit ».
  Une affiliation en attente ou close ne donne rien. Un compte suspendu n'a déjà pas de session.
- **Encadrants en public** : on n'expose ni l'identifiant de rattachement ni la version, ni téléphone ni email.
- **Forums privés** : jamais dans `ClubFiche` ; seulement dans `/vie`.
- **Commande** : préfixes d'identifiant exacts (`preprod.` et `figurant.preprod.`, comparés au début de la chaîne).
  Elle ne prend aucune entrée de l'utilisateur et refuse hors production sans `--forcer`. Chaque effacement et la
  révocation sont inscrits au journal d'audit, au nom de « la commande de retrait », sans auteur humain.
- ADR-0022 amende la règle des membres, avec RULES.md et PRD Q20 dans le même commit.

## Tests

- **Retrait (critique : points et données personnelles)**, test écrit avant le code. Une base semée avec
  `seed_preprod` plus un élève réel du même club, qui a des points et un poste. On vérifie :
  - l'étape à blanc n'écrit rien ;
  - `--appliquer` annule les points de test et efface ou révoque les comptes ;
  - le compte réel est intact ;
  - le club est renommé et redevient en constitution s'il est vide ;
  - une seconde exécution ne trouve rien ;
  - la commande refuse en préproduction.
- **Fiche publique** : contenu complet sur un club semé, et aucune donnée d'élève dans la réponse.
  - Un club en constitution s'affiche, un club refusé donne 404.
- **`/vie`** : matrice d'accès :
  - accès accordé : membre, président, encadrant rattaché, collaborateur national, collaborateur de la bonne DRE ;
  - refusé : élève d'un autre club, encadrant d'un autre club, collaborateur d'une autre DRE, affiliation en
    attente, visiteur (401).
- **Site** : test de rendu de la page, publique puis membre (vitest), et tests des messages des trois langues
  (existant).
- **Parcours e2e** : un ajout au parcours existant des clubs. Un visiteur ouvre la fiche et voit les encadrants, pas
  de membres ; `e2e.eleve` voit la liste de son club.

## Risques

- **Comptes réels au nom proche** : élèves et encadrants choisissent leur identifiant. Un vrai compte pourrait donc
  commencer par `preprod.` (vérifié le 2026-12-08). La commande ne vise que les identifiants exacts du seed et le
  motif exact des figurants, et un test fixe ce point. L'étape à blanc affiche la liste, pour un contrôle humain
  avant `--appliquer`.
- **Production sans super-administrateur** : révoquer `preprod.admin` pourrait laisser la production sans
  super-administrateur. La commande refuse alors, sans rien écrire.
- **Contenus publiés par les comptes de test** : ils restent, signés « Ancien membre ». La sortie de la commande les
  compte, pour que l'équipe les retire depuis la modération si elle le souhaite.
- **Taille de la fiche publique** : on la borne à 6 événements à venir, 6 passés, les actualités existantes (6) et
  les forums ouverts (plafond déjà existant par club). On ne pagine pas.
- **Exécution en production par l'utilisateur** : l'agent ne la lance pas. La procédure est écrite pas à pas dans
  `deploy/README.md`.
