# 061 — Tâches

<!-- Ordonnées. Chaque tâche est petite, testable et committable seule. Cochée dès qu'elle est faite et commitée. -->

## API

- [x] 1. **Extraire `_mettre_en_ligne` de `approuver`** (`moderation/decisions.py`), sans changer le comportement.
      Lancer la suite complète.
- [x] 2. **Écrire les tests de `tests/test_articles_equipe.py`**, en échec : droits, parcours, relecture, version,
      retrait, suppression et absence de points. Cette tâche passe avant le code parce que les droits sont une
      partie critique (`docs/TESTING.md`).
- [x] 3. **Créer le type `article_equipe`, son service et son routeur** (`articles/equipe.py`,
      `articles/router_admin.py`, `main.py`), et rendre le module « Contenus » disponible dans le catalogue, avec sa
      note. Les tests de la tâche 2 passent.
- [x] 4. **Mettre à jour la lecture publique** : `TYPES`, signature « équipe », paramètre `taille`, et `une` dans
      `GET /articles`. Les commentaires et les partages acceptent `article_equipe`. Tests de lecture publique, de
      commentaires et de partages.
- [x] 5. **Créer la une** : migration `article_a_la_une`, `articles/une.py`, routes `PUT` et `DELETE
/admin/articles/une`, et libération à chaque retrait (crochets `au_retrait` et retrait définitif). Écrire les
      tests de la une et de la migration avant le code.
- [x] 6. **Ajouter les articles de l'équipe au jeu de démonstration et régénérer les types** : `seed_dev` (deux
      articles de l'équipe, dont un à la une), `openapi.json`, `schema.gen.ts`. Lint et suite complète de l'API.

## Site

- [x] 7. **Brancher le client et l'éditeur** : nature `equipe` dans `client.ts`, `Editeur.tsx` et `Photos.tsx`, avec
      le bouton « Publier » ou « Envoyer en relecture » selon le droit. Tests de l'éditeur.
- [x] 8. **Créer les pages `/admin/articles`** (liste, nouveau, fiche) : bloc « À la une », retrait, republication,
      entrée dans le menu. Tests d'accès.
- [x] 9. **Réécrire le magazine sur l'API** : rubriques par axe, une, « Voir plus », état vide. Rediriger
      `/articles` vers `/magazine`, corriger les liens et le fil d'Ariane, ajouter la signature « équipe » dans
      `PageArticle`. Tests du magazine.
- [x] 10. **Brancher l'accueil** : une, 6 suivants, état vide, carrousel caché sous 3 articles, chargeur tolérant à
      une API absente. Tests de l'accueil.
- [x] 11. **Nettoyer** : articles fictifs et leurs clés retirés des trois langues, images inutiles supprimées,
      `PAGES_TRADUITES` gardé (voir le plan), puis `npm run langues`, lint, typage et tests du site.

## Clôture

- [x] 12. **Vérifier au navigateur** : écrire, publier, mettre à la une, retirer, republier, puis contrôler
      l'accueil, le magazine, le filtre et la redirection, à 375 px (base jetable, 2026-12-02). Le clavier n'a pas
      été vérifié.
- [x] 13. **Documenter** : note dans l'ADR-0009, `TASKS.md`, et `SECURITY.md` si un point change.
- [x] Vérifier tous les critères d'acceptation de `spec.md` (tests de l'API et du site, navigateur le 2026-12-02).
- [x] Faire relire par le sous-agent `reviewer` (2026-12-02). Corrigé ensuite : « Voir plus » qui répétait un
      article, la mention « en français » de l'accueil, le journal de la création et de la modification, la une
      libérée au retrait définitif et choisie sous verrou, le plafond de la file de l'équipe, le second clic sur un
      filtre, la panne de l'API sur le magazine, le badge de la modération et la clé `articles_fil` inutilisée.
- [ ] Plus tard : tests de rendu des pages du magazine et de l'accueil (la logique de pagination et de carrousel
      est testée dans `src/lib/magazine.test.ts`), et test `upgrade` puis `downgrade` de la migration.
