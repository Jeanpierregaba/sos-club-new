# 055 — Plan technique

## Approche

Réutiliser les liens de la spec 039 (`lien_mot_de_passe`, empreinte du jeton, 30 minutes, usage unique) et la page
`/mot-de-passe/nouveau`. Deux portes d'entrée distinctes : la demande publique garde sa liste d'adresses fiables, sans
collaborateur ; la route admin crée le lien après ses propres contrôles. À l'ouverture du lien, l'éligibilité accepte
en plus un collaborateur actif dont l'accès n'a pas pris fin.

## Fichiers touchés

- `backend/app/comptes/oubli.py` : séparer l'éligibilité de la demande (inchangée) de celle de l'ouverture.
- `backend/app/admin/collaborateurs.py`, `router.py` : envoi du lien, contrôles et journal.
- `backend/app/courriel/messages.py` : message qui nomme l'équipe, sans motif.
- `src/routes/_connecte/admin/collaborateurs.$id.tsx` : bouton et motif.
- `src/routes/_connecte/admin/double-authentification.tsx` et le menu : section « Mot de passe ».
- `src/lib/admin.ts` : libellé du journal. `backend/openapi.json` et `src/lib/api/schema.gen.ts` régénérés.

## Données

Aucune migration : la table des liens existe.

## API / interfaces

`POST /api/admin/collaborateurs/{id}/lien-mot-de-passe` (super-administrateur, motif) → la fiche à jour, ou 409 si le
compte n'est pas actif, 403 pour soi-même, 503 si l'e-mail n'a pas pu partir. Le changement par le collaborateur
utilise la route existante `POST /api/comptes/mot-de-passe`.

## Dépendances

Aucune.

## Sécurité

Super-administrateur avec double authentification ; jamais soi-même ; aucun jeton au journal ni dans la réponse ;
réponse publique inchangée ; double authentification conservée. À reporter dans `docs/SECURITY.md`.

## Tests

En TDD (partie critique, `docs/TESTING.md`) : chaque critère, les refus, la concurrence de deux envois, et la
non-régression de la demande publique.

## Verrous (relecture du 2026-11-30)

- L'e-mail part **avant** l'écriture du lien, sans verrou ni transaction : un envoi lent ne bloque rien, et la demande
  publique ne trahit pas le compte par son temps de réponse. Le compte est relu sous verrou après l'envoi :
  suspendu entre-temps, il n'a pas de lien et l'auteur en est prévenu (409).
- Un mot de passe se vérifie sans verrou (Argon2 est long), puis le compte est verrouillé et relu avant d'ouvrir une
  session ou une étape, de rehacher ou de changer le mot de passe : sinon l'ancien mot de passe pourrait l'emporter.
- Ordre : le compte, puis ses étapes, ses sessions et ses liens. La purge des vieux liens a sa propre transaction.

## Risques

Élargir l'éligibilité par erreur à la demande publique : d'où deux fonctions séparées et un test dédié.
