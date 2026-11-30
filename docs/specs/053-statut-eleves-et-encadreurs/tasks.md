# 053 — Tâches

Dans l'ordre d'exécution. Les tests des parties critiques précèdent le code.

- [x] 1. Documents : ADR-0016, notes dans les ADR-0003, 0011 et 0013, PRD (Q12, Q17 à Q19), `TASKS.md`
- [x] 2. Migration (`fiche_avant_le`, `poste_bureau`, clôture des passations), montée et retour arrière testés
- [x] 3. Tests puis code de `eleves/statut.py` : toutes les situations, concordance Python et SQL
- [x] 4. Fixtures de tests : élève à jour de sa fiche, fixture `membre`
- [x] 5. Tests puis code : quiz, défi du jour et certification (restreint, non membre, 3 quiz, reprise, concurrence)
- [x] 6. Tests puis code : points gelés, aucun gain de non-membre, bienvenue gardée, étoiles
- [x] 7. Tests puis code : classement public, rang personnel, gel, carte, classement interne
- [x] 8. Tests puis code : adhésions décidées par l'équipe seulement sans encadreur actif
- [x] 9. Tests puis code de `clubs/bureau.py` : présidence, postes, secours ; retrait du circuit des passations
- [x] 10. Espace de l'élève côté API ; `openapi.json` et types du site ; seeds de dev et de préprod
- [x] 11. Site : « Mon Club Santé » de l'encadreur (président, bureau), liste des membres, admin en secours
- [x] 12. Site : bandeau de la fiche et messages sur Jeux, quiz et certification, en trois langues
- [ ] 13. Vérifier au navigateur, à 375 px et sur ordinateur : pages publiques vérifiées en trois langues ; restent les
      écrans connectés (élève restreint, élève sans club, encadreur, équipe)
- [x] 14. Vérifier tous les critères de `spec.md` ; suites complètes, lint, typecheck et build
- [x] 15. Relecture par le sous-agent `reviewer`, puis les corrections
- [x] 16. Clôture : `TASKS.md`, `docs/ROADMAP.md`, cases cochées
