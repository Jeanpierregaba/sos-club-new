# 059 — Tâches

- [x] 1. Tables, migration et reprise des 7 rôles (test de migration d'abord)
- [x] 2. Rôles : lister, créer, dupliquer, désactiver
- [x] 3. Rôles : aperçu et propagation (tests d'abord)
- [x] 4. Collaborateur : rôle, sur mesure, réalignement, version
- [x] 5. Compte : nom, prénom, identifiant
- [x] 6. E-mail confirmé, invité et délai de 24 heures (tests d'abord)
- [x] 7. Super-administrateurs (tests d'abord)
- [x] 8. Site : liste avec « Modifier » et fiche en onglets
- [x] 9. Site : rôles, aperçu, grille
- [x] 10. Site : compte, e-mail, confirmation, super-administrateur
- [x] 11. Note de l'ADR-0008, `docs/SECURITY.md`
- [ ] Mettre à jour le guide du super-administrateur (seul un PDF existe, sans source)
- [ ] Vérifier tous les critères d'acceptation de spec.md (reste 375 px et clavier)
- [ ] Vérifier au navigateur : bureau vu avant les corrections de la relecture ; à 375 px, seuls la liste, la fiche,
      l'e-mail et la confirmation ont été vus. Reste : 375 px des rôles et des super-administrateurs, clavier
- [x] Relecture par le sous-agent reviewer, puis `/audit-securite`

## Constat connu

- Un caractère nul dans le nom ou le prénom à l'invitation répond 500 (gravité basse, antérieur à cette spec).
