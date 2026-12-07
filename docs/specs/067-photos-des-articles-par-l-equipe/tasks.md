# 067 — Tâches

- [x] 1. Écrire `backend/tests/test_moderation_photos_equipe.py` (droits, états, publication de la révision,
      remplacement, notification, journal) : les tests échouent.
- [x] 2. Moteur des photos : `ajouter`, `modifier` et `retirer` sur une version donnée, et `remplacer` ;
      sans version donnée, le moteur ouvre toujours la version de travail de l'auteur. Les tests de l'auteur passent sans changement.
- [x] 3. `moderation/photos_equipe.py` : version cible selon l'état, révision publiée pour un article en ligne,
      notification sans doublon, journal ; routes sous `/admin/moderation/{id}/photos` ; `photos_modifiables` dans
      l'aperçu. Les tests de la tâche 1 passent.
- [x] 4. Types de l'API (`export_openapi`, `api:types`) et fonctions du client.
- [x] 5. `Photos.tsx` avec adaptateur et « Remplacer » ; tests du composant.
- [x] 6. Aperçu de modération : bloc Photos modifiable selon `photos_modifiables` ; libellés du journal ; tests.
- [x] 7. Vérification au navigateur : ajout, remplacement et retrait sur un article en attente puis sur un article
      publié, et la notification de l'élève.
- [x] Vérifier tous les critères d'acceptation de spec.md
- [x] Relecture par le sous-agent reviewer (corrigé : journal des changements de légende, couverture et ordre ;
      « Remplacer » après le retrait de la photo visée ; changement vide refusé ; « Ajoutée par l'équipe » ;
      SECURITY.md ; tests de panne du stockage, d'état retiré et de refus sans effet)
