# Plan — 073

## Règles et décisions

- `docs/RULES.md` : « rien n'est publié sans validation de l'équipe nationale » devient « … sans la décision d'un
  membre de l'équipe nationale habilité ; pour la bibliothèque, sa publication tient lieu de validation (spec 073) ».
- ADR-0021 amendé (le validateur n'est plus nommé, la publication directe s'étend au droit « approuver »). PRD
  (spec 028 dans les critères) mis à jour. `docs/SECURITY.md` : risque accepté, pas de second regard.

## API (`backend/app/bibliotheque/`)

- `models.py` : `EtatRessource` sans `soumis` ; contrainte `publiee_complete` inchangée, car chaque publication
  écrit `VALIDATEUR_NEUTRE` (compatibilité avec la version précédente de l'API, après la relecture) ; colonnes
  `soumis_par`, `soumis_le` gardées (historique), plus écrites.
- `gestion.py` : `publier(db, acces, id, ip)` remplace `soumettre`, `reprendre`, `approuver`, `refuser`,
  `publier_directement` ; vérifie `_publiable`, passe à `publie`, `publie_le`, `deja_publiee`, journal.
- `router_gestion.py` : `POST /admin/bibliotheque/{id}/publier` avec `exiger_permission("bibliotheque", approuver)` ;
  routes retirées.
- `schemas.py` : `Approbation` supprimé ; `validateur_*`, `soumis_le` retirés de `RessourceGestion` et de la vue
  publique.
- `public.py` : plus d'assertion ni de champ validateur.
- `livres_officiels.py`, `seed_dev.py` : plus d'état `soumis` ; le validateur neutre est écrit.
- `admin/catalogue.py` : l'action « soumettre » retirée du module Bibliothèque (préparer = consulter, créer,
  modifier).

## Migration

1. `UPDATE ressource SET etat = 'brouillon' WHERE etat = 'soumis'`.
2. Contraintes `etat` (sans `soumis`) et `publiee_complete` réécrites.
3. `DELETE FROM permission_role / permission` pour `bibliotheque:soumettre` (selon la forme des tables).
4. `downgrade` : contraintes d'origine ; ne peut rendre l'état « soumis » ni les droits retirés (documenté).

## Site

- `src/components/bibliotheque/CarteRessource.tsx` : plus de « Validé par ».
- `src/routes/_connecte/admin/bibliotheque.$id.tsx` : un seul bouton « Publier » (sans champs validateur), plus de
  soumettre, reprendre, approuver ni refuser ; liste admin sans filtre « Soumis ».
- `src/lib/api/client.ts` : fonctions retirées, `publierRessource`.
- `src/routes/carte-des-clubs.tsx` : le `<select>` devient un groupe de trois boutons (`role="radiogroup"` ou
  `aria-pressed`), compteurs calculés depuis `statuts`. Clés de langue ajoutées si besoin.

## Tests

- `backend/tests/test_bibliotheque_gestion.py` et `test_bibliotheque_public.py` réécrits pour le nouveau circuit.
- Test de la migration (soumis → brouillon, validateur gardé).
- Vitest : carte d'une ressource sans validateur ; filtre des clubs.
- e2e : parcours de la bibliothèque mis à jour s'il passe par la soumission.
