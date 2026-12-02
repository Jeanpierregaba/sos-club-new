# 064 — Plan technique

## Approche

Tout le métier existe dans `clubs/affiliations.retirer_affiliation` (paramètre `par`, motif, poste libéré,
recalcul, journal) : il manque une route de l'équipe et la notification de l'élève. On ajoute
`membres_admin.retirer(db, acces, club_id, affiliation_id, version, motif, ip)`, qui vérifie le périmètre comme
`membres_du_club`, verrouille le club et l'affiliation, appelle `retirer_affiliation(..., par="equipe",
perimetre=dre)`, puis notifie l'élève. Si l'encadreur ne notifie pas aujourd'hui, la notification est ajoutée dans
`retirer_affiliation` pour les deux chemins (comportement aligné).

## Fichiers touchés

- `backend/app/clubs/membres_admin.py` : `retirer`.
- `backend/app/clubs/router.py` : `POST /api/admin/clubs/{club_id}/membres/{affiliation_id}/retirer`
  (`Decideur`, corps `{motif, version}`).
- `backend/app/clubs/schemas.py` : `RetraitEntree` si l'existant ne convient pas ; `MembreClub` expose `version`
  et `affiliation_id` s'ils manquent.
- `backend/app/clubs/affiliations.py` : notification de l'élève (si absente).
- `backend/openapi.json`, `src/lib/api/schema.gen.ts`, `src/lib/api/client.ts` (`adminRetirerMembre`).
- `src/components/admin/SuiviClubs.tsx` : bouton « Retirer du club » dans la liste des membres, dialogue du motif,
  rechargement de la fiche ; `peut(admin, "clubs", "approuver")`.
- Tests : `backend/tests/test_clubs_retrait_equipe.py` (nouveau), `SuiviClubs.test.tsx`.

## Données

Aucune migration : les colonnes `retire_le`, `retire_par`, `motif_retrait` existent.

## API / interfaces

`POST /api/admin/clubs/{club_id}/membres/{affiliation_id}/retirer` `{motif: str (10..500), version: int}` →
200 `FicheSuivi` ; 403, 404, 409, 422.

## Dépendances

Aucune.

## Sécurité

Droit vérifié par la route, périmètre DRE dans le service (réponse 404 hors périmètre, ADR-0003) ; motif
journalisé, jamais de nom d'élève dans le journal (identifiants seulement).

## Tests

pytest : succès national et DRE, hors DRE, sans droit, motif, président, version périmée, affiliation d'un autre
club, recalcul et échéance, notification, journal. Vitest : bouton visible selon le droit, dialogue, motif minimal.

## Risques

Faibles : réutilisation d'un chemin déjà testé par la spec 033.
