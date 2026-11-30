# 053 — Tâches

Dans l'ordre d'exécution. Les tests des parties critiques précèdent le code.

- [ ] 1. Documents : ADR-0016, notes dans les ADR-0003, 0011 et 0013, PRD (Q12, Q17 à Q19), `TASKS.md`
- [ ] 2. Migration (`fiche_avant_le`, `poste_bureau`, clôture des passations), montée et retour arrière testés
- [ ] 3. Tests puis code de `eleves/statut.py` : toutes les situations, concordance Python et SQL
- [ ] 4. Fixtures de tests : élève à jour de sa fiche, fixture `membre`
- [ ] 5. Tests puis code : quiz, défi du jour et certification (restreint, non membre, 3 quiz, reprise, concurrence)
- [ ] 6. Tests puis code : points gelés, aucun gain de non-membre, bienvenue gardée, étoiles
- [ ] 7. Tests puis code : classement public, rang personnel, gel, carte, classement interne
- [ ] 8. Tests puis code : adhésions décidées par l'équipe seulement sans encadreur actif
- [ ] 9. Tests puis code de `clubs/bureau.py` : présidence, postes, secours ; retrait du circuit des passations
- [ ] 10. Espace de l'élève côté API ; `openapi.json` et types du site ; seeds de dev et de préprod
- [ ] 11. Site : « Mon Club Santé » de l'encadreur (président, bureau), liste des membres, admin en secours
- [ ] 12. Site : bandeau de la fiche et messages sur Jeux, quiz et certification, en trois langues
- [ ] 13. Vérifier au navigateur, à 375 px et sur ordinateur
- [ ] 14. Vérifier tous les critères de `spec.md` ; suites complètes, lint, typecheck et build
- [ ] 15. Relecture par le sous-agent `reviewer`, puis les corrections
- [ ] 16. Clôture : `TASKS.md`, `docs/ROADMAP.md`, cases cochées
