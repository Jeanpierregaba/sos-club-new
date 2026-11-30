# 053 — Plan technique

## Approche

Le statut d'un élève est **calculé**, jamais stocké, dans un seul module : `app/eleves/statut.py`. Tous les accès
(quiz, défi, certification, crédit de points, classements) passent par lui. Rien à planifier : la restriction tombe
et se lève d'elle-même, à la lecture.

- `restreint` : pas de `fiche_eleve.complete_le`, `eleve.fiche_avant_le` dépassé, et pas ancien élève.
- `membre` : une adhésion `active` dans un club vivant (en constitution, actif, en régularisation ou suspendu).
- Les mêmes règles existent en Python (une personne) et en SQL (classements), avec un test qui les compare.

## Fichiers touchés

API, créés :

- `eleves/statut.py` : le statut et ses conditions SQL ;
- `clubs/bureau.py` : président et postes, pour l'encadreur et, en secours, pour l'équipe ;
- une migration Alembic après `48e09ccc828b` ; `docs/decisions/0016-statut-des-eleves-et-role-des-encadreurs.md`.

API, modifiés :

- `quiz/dependances.py` : `peut_certifier` exige membre et non restreint, `peut_jouer` exige non restreint ;
- `quiz/partie.py` : limite de 3 quiz différents sous le verrou du joueur, et certification refusée au lancement comme
  à la reprise ;
- `jeux/router_quiz.py` : quiz restants de l'élève non membre ; `jeux/defis.py` et `jeux/router.py` : refus restreint ;
- `jeux/progression.py` : pas d'étoile sans droit de gagner (sinon son bonus serait perdu pour de bon) ;
- `points/service.py` : `crediter` n'écrit rien pour un élève restreint ou non membre, **sauf la bienvenue**, versée
  avant l'adhésion ;
- `points/classements.py` : classement public, rang personnel, photo du gel, carte, et classement interne ;
- `clubs/membres_admin.py` : l'équipe ne décide que sans encadreur actif, sous verrou du club ;
- `clubs/affiliations.py` : libère le poste au retrait, au changement d'établissement et à la fusion ;
- `clubs/service.py`, `rattachements.py`, `verification.py`, `mon_club_sante.py`, `router.py`, `schemas.py` : retrait du
  circuit des passations, remplacé par `bureau.py` ;
- `eleves/service.py` : statut, échéance et quiz restants dans l'espace ; `seed_dev.py` et `seed_preprod.py`.

Site : `MonClubSante.tsx` (présidence et bureau), `ListeMembres.tsx` (postes), `BlocClub.tsx` (fin de la passation),
`admin/clubs.tsx` et `SuiviClubs.tsx` (secours), `mon-espace.tsx` (bandeau), pages Jeux, quiz et certification
(messages), `lib/erreurs.ts` et les trois fichiers `messages/` pour les pages traduites.

## Données

Migration non destructive :

- `eleve.fiche_avant_le` (date et heure, non nulle), par défaut `now() + 15 jours`. Les lignes existantes reçoivent
  la date de la migration + 15 jours : chaque environnement a ainsi son propre délai.
- `poste_bureau` : club, adhésion, poste, attribué le / par, retiré le / par. Deux index uniques partiels
  (`retire_le IS NULL`) : un élève par poste et par club, un poste par adhésion. Le président reste `club.president_id`.
- Les passations en attente passent à `refusee`, avec le motif « La présidence est maintenant décidée par les
  encadreurs du club. ». La table est gardée : la désignation y écrit une ligne `validee`, pour l'historique.

Le retour arrière retire la colonne et la table, mais ne rouvre pas les passations.

## API / interfaces

| Route                                                      | Qui                                              |
| ---------------------------------------------------------- | ------------------------------------------------ |
| `PUT /api/clubs/mon-club-sante/president`                  | encadreur actif du club, effet immédiat          |
| `PUT` et `DELETE /api/clubs/mon-club-sante/bureau/{poste}` | encadreur actif du club                          |
| `PUT /api/admin/clubs/{club_id}/president`                 | équipe (`clubs:approuver`), sans encadreur actif |

Retirées : `/moi/passation`, `/moi/passation/annuler`, `/{club_id}/passation/*`, `POST /mon-club-sante/president`,
`/admin/clubs/passations*`. Un refus porte `X-Raison` : `fiche-incomplete`, `non-membre` ou `limite-quiz`.

## Dépendances

Aucune.

## Sécurité

- Droit vérifié sur chaque club : un encadreur d'un autre club reçoit 404 ; l'équipe reste dans sa DRE.
- Pseudonymes seulement ; postes absents de toute route publique (test sur les schémas publics).
- Décisions journalisées avec avant/après. Le contenu de la fiche n'entre ni au journal ni dans les réponses.

## Tests

TDD pour le statut, les points, les accès et les classements (parties critiques). `creer_eleve` sert dans 66
fichiers de tests : la fixture créera par défaut un élève à jour de sa fiche, et une fixture `membre` ajoutera
l'adhésion là où un test joue, gagne ou se classe. Les tests de l'ancien circuit (`test_clubs_passation*.py`) sont
réécrits pour la désignation, pas supprimés sans équivalent.

## Risques

- **Bloquant, traité : +100 de bienvenue.** Versé avant l'adhésion : sans exception, plus aucun nouvel élève ne le
  recevrait.
- **Bloquant, opérationnel.** À la mise en ligne, tout élève à l'adhésion non validée perd la certification et tombe
  à 3 quiz. Parade : valider les adhésions en attente avant la fusion dans `main`.
- **Important : reprise d'une partie.** `reprendre` et `repondre` vérifient aussi le statut, pas seulement le lancement.
- **Important : course** entre le départ du dernier encadreur et une décision de l'équipe : verrou du club des deux
  côtés, comme `liberer_passation` aujourd'hui.
- **Important : deux règles jumelles** (Python et SQL) : un test de concordance sur toutes les situations.
- **Accepté : un gain refusé ne consomme pas sa clé.** Un quiz réussi sans droit rapporte s'il est réussi de nouveau
  une fois membre ; il n'y a aucun rattrapage automatique.
- **Accepté : classements.** Le rang de beaucoup d'élèves change le jour de la mise en ligne.
