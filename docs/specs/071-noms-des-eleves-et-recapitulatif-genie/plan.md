# 071 — Plan technique

## Approche

Ajouter le prénom et le nom aux réponses de l'API déjà réservées aux encadrants rattachés (« Mon Club Santé »), sans
nouvelle route ni migration, puis adapter l'affichage. Pour le récapitulatif, composer un e-mail dans
`courriel/messages.py` et l'envoyer après la validation de la transaction d'envoi, comme l'avis d'activation d'un
encadrant (spec 018) : un échec d'envoi est journalisé, jamais remonté.

## Fichiers touchés

- `backend/app/clubs/schemas.py` : `AffiliationDuClub` et `PosteAttribue` gagnent `prenom` et `nom` ;
  `MonClubSante` gagne `president_prenom` et `president_nom` (le pseudonyme reste).
- `backend/app/clubs/mon_club_sante.py` : remplir ces champs (jointure déjà présente sur `Utilisateur`) ; tri des
  confirmés par nom puis prénom ; docstring mise à jour (décision 4 remplacée).
- `backend/app/courriel/gabarit.py` : `rendre(..., sections=[(titre, lignes)])`, rendu en texte et en HTML échappé.
- `backend/app/courriel/messages.py` : `genie_inscription_envoyee(prenom, recap)`.
- `backend/app/genie_imhotep/inscriptions.py` : `envoyer` compose le récapitulatif depuis `_contenu` et l'envoie à
  chaque encadrant inscrit après `commit` ; aide `_envoyer_recapitulatif` protégée comme `_prevenir` de la
  vérification.
- `src/lib/api/schema.d.ts` (régénéré) et `src/lib/api/client.ts` si des types y sont repris.
- `src/components/clubs/MonClubSante.tsx` : affichage « Prénom Nom », classe, pseudonyme ; bureau et président ;
  liste de choix ; libellés d'accessibilité.
- `src/components/clubs/ReinitialiserMembre.tsx` : reçoit le nom à afficher.
- `src/components/genie-imhotep/FicheInscription.tsx` : « Prénom Nom (classe, pseudonyme) ».
- Docs : ADR-0022 (amendement), `docs/RULES.md` si la phrase sur le cercle du club le nécessite, spec 033 (renvoi
  vers la 071), `TASKS.md`.

## Données

Aucune migration.

## API / interfaces

- `GET /api/mon-club-sante` et `GET /api/mon-club-sante/affiliations` (routes existantes, mêmes droits) : champs
  ajoutés, aucun retiré.
- Aucune nouvelle route.

## Dépendances

Aucune.

## Sécurité

- Les noms ne sortent que par des routes déjà limitées à l'encadrant rattaché (`club_de_l_encadreur`), vérifiées à
  chaque appel (ADR-0003). Tests de non-régression : élève, encadrant d'un autre club, encadrant non vérifié.
- Aucun nom d'élève ajouté à une réponse publique ou mise en cache.
- E-mail : envoyé seulement aux adresses des encadrants inscrits, lues en base ; contenu échappé en HTML. Les
  contacts d'élèves y figurent par décision de l'utilisateur (décision 3) ; aucun journal ne les reprend.

## Tests

- API : noms présents pour l'encadrant rattaché, absents pour les autres profils ; tri ; président et bureau nommés.
- API : envoi de la fiche → un e-mail par encadrant inscrit avec adresse (envoi simulé), contenu attendu ; nouvel
  envoi après correction → nouvel e-mail ; échec SMTP → envoi réussi quand même ; envoi refusé → aucun e-mail.
- Gabarit : sections échappées en HTML.
- Site : `MonClubSante` et `FicheInscription` affichent « Prénom Nom » (tests vitest).

## Risques

- Un e-mail avec des contacts d'élèves quitte la plateforme : accepté (décision 3), limité aux encadrants inscrits.
- L'envoi d'e-mails rallonge la réponse d'envoi de la fiche (3 envois au plus) : acceptable, comme l'activation.
