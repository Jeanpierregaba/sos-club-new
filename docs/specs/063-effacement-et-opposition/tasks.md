# 063 — Tâches

- [x] 1. Écrire les tests de l'API (inventaire des colonnes, demande, annulation, tâche, équipe, signatures,
      classements, vérifications) : ils échouent.
- [x] 2. Migration (statut `efface`, dates, contrainte de l'e-mail, `masquer_des_classements`) et modèles.
- [x] 3. `comptes/effacement.py` : demander, annuler, effacer, tâche quotidienne ; routes `/api/moi/effacement`.
- [x] 4. Connexion pendant le délai et après l'effacement ; cartes et certificats « plus valide ».
- [x] 5. Signatures « Ancien membre » (articles, commentaires, forums, rapports) et classements avec opposition.
- [x] 6. Route de l'équipe `POST /api/admin/inscrits/{id}/effacer`.
- [x] 7. Site : profil (suppression, opposition), écran du délai, bouton de la fiche admin, `signer`, types.
- [x] 8. Docs : SECURITY.md, ARCHITECTURE.md, PRD.md, deploy/README.md (cron, étape 8 quater). La page de
      confidentialité n'existe pas encore : à rédiger avec le juriste (questions ouvertes de la spec).
- [x] Vérifier tous les critères d'acceptation de spec.md (chacun couvert par un test de l'API ou du site)
- [x] Relecture par le sous-agent reviewer (2026-12-02) : corrigés — modification en attente d'un article publié
      (reste en ligne), actions de l'équipe sur un compte effacé ou en délai (409), parcours et axes de la fiche,
      tâche robuste aux échecs (code de sortie), limite d'essais du mot de passe (429), profil anonyme pendant le
      délai (articles, certificat), palmarès « Lauréat anonyme », partie de quiz et invitations closes, filtre de
      statut de la liste des inscrits. Exception documentée : le journal d'audit (plan, « Sécurité »).
- [ ] À vérifier au navigateur, connecté : en-tête des pages publiques pendant le délai (pas de message d'erreur
      visible), parcours complet de suppression et « Garder mon compte ».
- [ ] Page de confidentialité (juriste) : délai, ce qui reste, sauvegardes, et le cas du mot de passe oublié
      pendant le délai (le lien « mot de passe oublié » exige un compte actif).
