# 070 — Tâches

<!-- Ordonnées. Chaque tâche est petite, testable et committable seule. Cochée dès qu'elle est faite et commitée. -->

## A. Retrait des données de test

- [x] 1. Vérifier qu'aucun compte réel ne peut porter un identifiant `preprod.…` ou `figurant.preprod.…`
      (inscription, création de compte, import), et le noter dans le plan.
- [x] 2. Écrire `tests/test_retirer_donnees_de_test.py`, d'abord en échec : - étape à blanc ; - retrait ; - compte réel intact ; - club renommé et en constitution ; - seconde exécution ; - refus en préproduction.
- [x] 3. Écrire `app/retirer_donnees_de_test.py`. Les tests passent.
- [x] 4. Documenter la procédure dans `deploy/README.md` : sauvegarde, étape à blanc, `--appliquer`, contrôle de la
      carte.

## B. Fiche du club

- [x] 5. ADR-0022 : les noms, prénoms et classes des membres sont visibles dans le club. Amender `docs/RULES.md` et
      PRD Q20.
- [x] 6. API publique : enrichir `ClubFiche` avec points, comptes, encadrants, événements et forums publics. Tests,
      dont l'absence de toute donnée d'élève.
- [x] 7. API connectée : `GET /api/clubs/{id}/vie`, avec bureau, membres et forums privés. Tests de la matrice
      d'accès.
- [x] 8. Régénérer les types (`export_openapi` puis `npm run api:types`).
- [x] 9. Site : blocs publics de `clubs.$id.tsx` (chiffres, encadrants, activités, forums), textes dans les trois
      langues, test de rendu.
- [x] 10. Site : bloc « Membres et bureau » chargé une fois connecté, avec la phrase pour les non-membres et l'erreur
      réseau. Test de rendu.
- [x] 11. Parcours e2e : un visiteur voit la fiche sans membres ; un élève voit la liste de son club.
- [x] 12. Vérification au navigateur : un club en constitution et un club actif, en visiteur, en élève et en
      encadrant, sur téléphone et ordinateur.

## Clôture

- [x] Vérifier tous les critères d'acceptation de spec.md
- [x] Relecture par le sous-agent reviewer
- [ ] Push sur `develop`, puis retrait lancé sur le VPS de production par l'utilisateur
