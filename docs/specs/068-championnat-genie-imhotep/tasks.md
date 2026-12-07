# 068 — Tâches

Premier temps : éditions et inscriptions.

- [x] 1. Écrire `backend/tests/test_genie_inscriptions.py` (droits, règles de la fiche, dates, conflit, validation,
      renvoi, notification, périmètre DRE, export, journal) : les tests échouent.
- [x] 2. Modèles, migration (tables, ligne du barème, 2e édition) et module de droits `genie_imhotep`.
- [x] 3. Éditions : créer, modifier ; routes admin. Tests des éditions. (La clôture vient avec le champion, tâche 10.)
- [x] 4. Inscriptions côté encadrant : lire, enregistrer, envoyer. Tests de la tâche 1 sur l'encadrant.
- [x] 5. Inscriptions côté équipe : liste, détail, validation, renvoi, notification, export CSV. Tests de la tâche 1.
- [x] 6. Types de l'API, client, page de l'encadrant (`mon-club.genie-imhotep`) et carte de « Mon club » ; tests du
      composant.
- [x] 7. Admin : menu, éditions, onglet Inscriptions ; libellés du journal ; seed de démonstration. Vérification au
      navigateur du premier temps.

Second temps : résultats et palmarès.

- [x] 8. Écrire `backend/tests/test_genie_resultats.py` et `test_genie_public.py` : les tests échouent.
- [x] 9. Rencontres, qualifiés sans rencontre et règles de qualification ; périmètre DRE et nationale.
- [x] 10. Champion, +200 points et correction de la finale ; joueurs primés ; clôture de l'édition.
- [x] 11. API publique, sans donnée personnelle. Les tests de la tâche 8 passent.
- [x] 12. Admin : onglets Rencontres et Primés ; tests des composants.
- [x] 13. Pages publiques : palmarès et Hall of Fame des éditions de l'API, page Inscription ; textes en trois langues.
      Vérification au navigateur du second temps. (Écart : pas de cache public, le middleware de l'API l'interdit.)
- [x] 14. `docs/SECURITY.md`, PRD (glossaire), ROADMAP, ADR-0020 accepté.
- [x] Vérifier tous les critères d'acceptation de spec.md
- [x] Relecture par le sous-agent reviewer (2026-12-07, second temps) : corrigés, le verrou de l'édition au renvoi et à
      la modification d'une fiche (course avec une saisie), les rencontres refusées avant la clôture des inscriptions et
      le coup d'envoi, le versement du champion rattrapé s'il manquait, la version à la suppression d'une rencontre, le
      404 avant le 403 pour une qualification d'une autre DRE, le `POST` d'un primé sans nom en réponse, le primé
      anonyme traduit par le site, le club B filtré sur la DRE du club A, la DRE masquée d'une rencontre nationale et
      les descriptions des pages d'une édition de l'API ; tests ajoutés (DRE face à la nationale, primés d'une DRE)
