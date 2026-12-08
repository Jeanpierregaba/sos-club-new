# 069 — Tâches

## A. Publication directe de la bibliothèque

- [x] A1. Tests de l'API : publication directe (réussite, sans PDF, magazine sans couverture, sans validateur, hors
      brouillon, non super administrateur), et approbation par un super administrateur contributeur.
- [x] A2. `publier_directement`, `_publiable` et `_publier` dans `gestion.py`, la route `POST …/publier`, le champ
      `publication_directe`, et l'exception super administrateur dans `approuver`.
- [x] A3. Site : bouton « Publier directement », fenêtre du validateur réutilisée, bouton « Publier » actif pour le
      super administrateur. Mettre à jour les types et les tests.
- [x] A4. Écrire l'ADR-0021 (partie bibliothèque) et mettre à jour `SECURITY.md` et la note de la spec 028.
      Lint, typecheck et tests. Commit.

## B. Annonces

- [x] B1. Tests de l'API des annonces : droits, validation, annonce en cours, chevauchement, arrêt, version, image
      non servie hors période, suppression qui efface les fichiers.
- [x] B2. Modèle, migration, schémas, service et routes. Module `annonces` au catalogue (créer et modifier
      sensibles).
- [x] B3. Admin : page « Annonces » (liste, création, modification, remplacement d'image, arrêt, suppression) et son
      entrée dans le menu. Tests.
- [x] B4. Site : `PopupAnnonce` (exclusions, une fois par visite, version, lien interne ou externe, accessibilité),
      ses textes dans les trois langues, puis son montage dans `__root.tsx`. Tests.
- [x] B5. Compléter l'ADR-0021 (partie annonces) et `SECURITY.md`. Lint, typecheck et tests. Vérification au
      navigateur : création dans l'admin, popup sur l'accueil, en `/en` et dans un espace connecté, absent de
      l'admin. Commit.

## Clôture

- [x] Relecture par le sous-agent `reviewer` et corrections.
- [x] Mettre à jour `TASKS.md`.
