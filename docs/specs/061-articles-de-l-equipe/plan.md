# 061 — Plan technique

## Approche

Les articles de l'équipe s'appuient sur le moteur de contenus de la spec 023 (ADR-0009). Ils deviennent un **nouveau type
de contenu `article_equipe`**, enregistré dans le registre des types. Ce choix est préféré au type `article` d'un élève
pour trois raisons :

- son propre domaine de droits (`domaine_droit="contenus"`) fait que seul un collaborateur avec « Contenus : approuver »
  le décide dans la file. C'est le mécanisme de l'agenda (spec 041) ;
- il ne rapporte aucun point (`actions_auteur` vide) ;
- les écrans « Mes articles » des élèves et des encadreurs, filtrés sur le type `article`, ne le voient pas.

Il partage avec les autres articles la lecture publique, les photos, l'adresse, les commentaires et les partages. Les
filtres qui visent aujourd'hui `type == "article"` dans la lecture publique, les commentaires et les partages acceptent
désormais les deux types.

**Publication directe.** La décision `approuver` de `moderation/decisions.py` est découpée en deux temps :

- les vérifications (verrou, périmètre, droit du type, auteur différent du modérateur, version) ;
- la mise en ligne elle-même, dans une nouvelle fonction `_mettre_en_ligne` : adresse, état, points, crochets, décision,
  notification et journal.

La publication directe d'un article de l'équipe appelle `_mettre_en_ligne` après ses propres vérifications :

- droit « Contenus : approuver » au niveau national ;
- type `article_equipe` ;
- version attendue.

Le collaborateur peut donc publier l'article qu'il a écrit, ce que la file interdit pour un contenu d'élève. La
décision « approuver » reste enregistrée, avec son auteur, dans l'historique et le journal.

**À la une.** La une tient dans une table d'une seule ligne, `article_a_la_une`. La lecture publique ne la retient que
si l'article est encore publié ; sinon, elle prend le dernier publié. Elle est aussi vidée dans la transaction de tout
retrait du site :

- le crochet `au_retrait` des trois types `article`, `actualite` et `article_equipe` ;
- le retrait définitif par son auteur ;
- le retrait par l'équipe.

**Site.** Le magazine et l'accueil lisent `GET /articles`, enrichi d'une une et d'une taille de page. `/articles`
redirige vers `/magazine`. L'éditeur `Editeur.tsx` gagne une nature `equipe`, qui le branche sur `/admin/articles`.

## Fichiers touchés

### API

- `backend/app/articles/equipe.py` (créé) : le type `article_equipe` et son enregistrement, puis le service de l'équipe :
  - lister, créer, lire, modifier, supprimer ;
  - envoyer en relecture, reprendre ;
  - publier, retirer du site, republier ;
  - photos.

  Chaque action charge le contenu par son id et vérifie son type, sans vérifier que l'auteur est le collaborateur (un
  article de l'équipe appartient à l'équipe). Elle journalise l'action. Les fonctions de `moderation/service.py` et
  `moderation/photos.py` sont réutilisées.

- `backend/app/articles/une.py` (créé) : `choisir`, `retirer_le_choix`, `liberer(db, contenu_id)` et `une_publique(db)`.
- `backend/app/articles/router_admin.py` (créé) : routes `/admin/articles`. Chaque route a sa garde
  `exiger_permission("contenus", <action>, national=True)`.
- `backend/app/articles/public.py` :
  - `TYPES` ajoute `article_equipe` ;
  - `signature()` renvoie `profil="equipe"` et le nom « Équipe nationale des Clubs Santé » ;
  - `lister()` reçoit `taille` et renvoie `une` en page 1.
- `backend/app/articles/schemas.py` :
  - `Signature.profil` ajoute `"equipe"` ;
  - `ArticlesPublics.une` ;
  - les schémas de l'équipe : `ArticleEquipe`, `ResumeArticleEquipe`, `ArticlesEquipe`, `ChoixUne`.
- `backend/app/articles/router.py` : `GET /articles` reçoit `taille` (de 1 à 24, 20 par défaut).
- `backend/app/articles/service.py` : `au_retrait=une.liberer` sur le type `article`.
- `backend/app/clubs/espace.py` ou le module du type `actualite` : `au_retrait=une.liberer`.
- `backend/app/moderation/decisions.py` : extraction de `_mettre_en_ligne`, et `liberer` appelé au retrait.
- `backend/app/moderation/service.py` : `retirer_definitivement` appelle le crochet `au_retrait` du type, s'il existe.
- `backend/app/commentaires/service.py` et `backend/app/partages/service.py` : le parent peut être un `article` ou un
  `article_equipe`.
- `backend/app/admin/catalogue.py` :
  - `contenus` devient disponible, avec le libellé « Articles de l'équipe » ;
  - nouvelle note : « Publier demande "Approuver" ; sans lui, "Soumettre" envoie l'article en relecture. Mettre à la
    une demande "Approuver". »
- `backend/app/main.py` : branche `router_admin` des articles.
- `backend/app/seed_dev.py` : deux articles de l'équipe publiés, dont un à la une, pour l'accueil en local.
- `backend/alembic/versions/<rev>_articles_de_l_equipe.py` (créé) : table `article_a_la_une`, et contraintes de
  `contenu` mises à jour (voir « Données »).
- `backend/openapi.json` : régénéré.

### Site

- `src/lib/api/client.ts` :
  - la nature `"equipe"` mène à `/admin/articles` ;
  - appels `publierArticleEquipe`, `retirerArticleEquipe`, `republierArticleEquipe`, `chargerArticlesEquipe`,
    `choisirUne` et `retirerUne` ;
  - `chargerArticles({ page, axe, taille })`.
- `src/lib/api/schema.gen.ts` : régénéré.
- `src/components/articles/Editeur.tsx` et `Photos.tsx` : nature `equipe`.
  - Avec « Approuver », le bouton principal devient « Publier » au lieu d'« Envoyer », et l'éditeur redirige vers
    `/admin/articles/$id`.
  - L'option « Afficher mon club » est cachée.
- `src/routes/_connecte/admin/articles.tsx`, `articles.index.tsx`, `articles.nouveau.tsx` et `articles.$id.tsx` (créés) :
  - la liste, avec ses filtres par état ;
  - le bloc « À la une », avec l'article choisi, le bouton « Retirer de la une » et le champ « Adresse d'un article » ;
  - l'éditeur ;
  - sur un article publié : les boutons « Retirer du site » (avec motif) et « Mettre à la une » ;
  - sur un article retiré : le bouton « Republier ».
- `src/routes/_connecte/admin.tsx` : entrée « Articles » dans le menu, si `peutNational(admin, "contenus", "consulter")`.
- `src/routes/magazine.tsx` : réécrit sur `GET /articles`.
  - Le chargeur lit `?axe` et la page ; les rubriques viennent des axes du référentiel public (`chargerAxes`).
  - La une est en grand, suivie des cartes et du bouton « Voir plus ».
  - Le bandeau et la partie « Écris pour le magazine » sont gardés.
  - Les articles fictifs, les compteurs et le type `Rubrique` sont supprimés.
- `src/routes/articles.index.tsx` : remplacé par une redirection, `beforeLoad` → `redirect({ to: "/magazine", search,
statusCode: 301 })`.
- `src/routes/articles.$adresse.tsx` : le fil d'Ariane et le retour mènent à `/magazine`.
- `src/components/articles/PageArticle.tsx` : signature « Équipe nationale des Clubs Santé » pour le profil `equipe`.
- `src/routes/index.tsx` :
  - le chargeur ajoute `chargerArticles({ taille: 6 }).catch(() => null)` ;
  - `ActualitesSection` lit la une et les suivants, avec l'état vide et le carrousel caché sous 3 articles ;
  - `aLaUne` et `stars` sont supprimés.
- `src/components/partages/MesPartages.tsx` et `src/routes/_connecte/mes-commentaires.tsx` : liens vers `/magazine`.
- `src/lib/langues-config.ts` et `src/lib/langues.test.ts` : `/articles` sort de `PAGES_TRADUITES`, puisque ce n'est
  plus qu'une redirection.
- `messages/fr.json`, `en.json` et `de.json` :
  - suppression des clés `mag_article_*`, `accueil_une_titre` et `accueil_une_texte`, `accueil_star_[1-3]_*` et des
    compteurs ;
  - ajout de `mag_vide`, `mag_voir_plus`, `mag_toutes_rubriques`, `accueil_actus_vide` et `signature_equipe`.
- `src/assets/` : suppression des images qui ne servent plus. Chaque image est vérifiée avec `grep` avant d'être
  retirée.

### Documentation

- `docs/specs/061-…/tasks.md`, `TASKS.md`.
- Une ligne dans l'ADR-0009 : le type `article_equipe` et sa publication directe.
- `docs/SECURITY.md` si un point change.

## Données

Migration `articles_de_l_equipe`, non destructive.

**Table `article_a_la_une` :**

| Colonne      | Type                                                               |
| ------------ | ------------------------------------------------------------------ |
| `id`         | `smallint`, clé primaire, `CHECK (id = 1)`                         |
| `contenu_id` | UUID, clé étrangère vers `contenu.id`, `ON DELETE CASCADE`, unique |
| `choisi_par` | UUID, clé étrangère vers `utilisateur.id`, `ON DELETE RESTRICT`    |
| `choisi_le`  | `timestamptz`                                                      |

Choisir une une est un `INSERT … ON CONFLICT (id) DO UPDATE` : la ligne unique garantit qu'il n'y a jamais deux unes,
même sous concurrence.

**Contraintes de `contenu` :** aucune ne liste le type `article`. `contenu_du_club` et `contenu_a_un_parent` excluent
déjà tout type qui n'y figure pas. Le nouveau type n'a ni club ni parent, et son adresse est exigée à la publication
comme pour un article. Aucune modification n'est donc attendue. La migration le vérifie par un test, sans changer de
contrainte.

**Droits :** les lignes `contenus:*` existent déjà dans `permission` et `permission_role` (spec 059). Le module devient
« disponible » dans le code seulement, sans migration de droits. Les droits par défaut ne changent pas :

| Rôle                     | Droits « Contenus »                                                      |
| ------------------------ | ------------------------------------------------------------------------ |
| admin national           | tous                                                                     |
| gestionnaire de contenus | consulter, créer, modifier, soumettre : il rédige et envoie en relecture |
| modérateur               | consulter seulement : il voit la liste mais ne publie pas                |

Le retour arrière supprime la table. Les articles de l'équipe restent dans `contenu`, mais l'ancien code ne les lit pas.

## API / interfaces

Toutes les routes de l'équipe exigent `national=True`.

| Méthode et route                                       | Droit « Contenus » | Effet                                                                   |
| ------------------------------------------------------ | ------------------ | ----------------------------------------------------------------------- |
| `GET /admin/articles?etat=`                            | consulter          | Les articles de l'équipe et la une actuelle                             |
| `POST /admin/articles`                                 | créer              | Un brouillon (201)                                                      |
| `GET /admin/articles/{id}`                             | consulter          | L'article, sa dernière décision et son historique                       |
| `PATCH /admin/articles/{id}`                           | modifier           | Change le brouillon (`version` exigée, 409 si elle a changé)            |
| `DELETE /admin/articles/{id}`                          | modifier           | Supprime un brouillon jamais publié (204), sinon 409                    |
| `POST /admin/articles/{id}/soumettre`                  | soumettre          | Envoie l'article dans la file                                           |
| `POST /admin/articles/{id}/reprendre`                  | modifier           | Retire l'article de la file                                             |
| `POST /admin/articles/{id}/publier`                    | approuver          | Publication directe, y compris d'une version en relecture               |
| `POST /admin/articles/{id}/retirer`                    | dépublier          | Retire l'article du site (motif d'au moins 10 caractères)               |
| `POST /admin/articles/{id}/republier`                  | approuver          | Remet en ligne un article retiré                                        |
| `POST`, `PATCH`, `DELETE /admin/articles/{id}/photos…` | modifier           | Comme la spec 024                                                       |
| `PUT /admin/articles/une`                              | approuver          | Met à la une : `{ "adresse": "…" }` ; 404 si inconnu, 422 si non publié |
| `DELETE /admin/articles/une`                           | approuver          | Plus de choix : la une revient au dernier publié                        |

**Lecture publique.** `GET /articles?page=&axe=&taille=` renvoie `ArticlesPublics { une: ResumeArticle | null,
articles, page, pages, total }`.

- En page 1 seulement, `une` contient la une, et `articles` ne la répète pas.
- Sans axe, la une est l'article choisi s'il est publié, sinon le plus récent ; avec un axe, c'est le plus récent de
  l'axe.
- `total` compte la une.
- `ResumeArticle.nature` gagne la valeur `"equipe"`, pour l'étiquette éventuelle.

**File de modération.** L'élément de file d'un `article_equipe` montre l'auteur « Équipe nationale ». Décider demande
« Modération : approuver » et « Contenus : approuver », par le mécanisme `domaine_droit`.

## Dépendances

Aucune nouvelle dépendance.

## Sécurité

- **Contrôle d'accès.** Il est vérifié sur chaque route (ADR-0003) : la garde `exiger_permission` au niveau national,
  et le type `article_equipe` vérifié à chaque chargement. Une route de l'équipe ne peut pas toucher l'article d'un
  élève.
- **Publication directe.** Elle n'est possible que pour `article_equipe` : la règle « on ne décide pas de son propre
  contenu » reste entière pour la file.
- **Nom du collaborateur.** La signature publique ne l'expose jamais ; il ne figure que dans l'historique et le
  journal, réservés aux administrateurs.
- **Validation.** Mêmes schémas et mêmes nettoyages que les articles : `_propre`, limites, texte rendu sans HTML
  brut par `TexteArticle`.
- **Photos.** Même chaîne que la spec 024 : vérification, recompression, suppression des métadonnées et attestation
  obligatoire.
- **Journal.** Chaque action est journalisée : création, modification, envoi en relecture, publication, retrait,
  republication, une choisie ou retirée.
- **Maintenance.** La garde existante s'applique déjà aux routes `/admin`.
- **Redirection.** La redirection `/articles` → `/magazine` ne recopie que le paramètre `axe`, validé, sans URL
  externe.

## Tests

**API** (pytest, avec un nouveau fichier `tests/test_articles_equipe.py`) :

- **Droits :** chaque route, avec et sans le droit, pour un collaborateur de DRE, un élève, un visiteur et une
  personne non connectée.
- **Parcours :** brouillon → publier → public signé « équipe », sans nom, sans point, journalisé.
- **Relecture :** brouillon → soumettre → la file → décision refusée avec seulement « Modération : approuver » →
  acceptée avec les deux droits.
- **Versions :** révision d'un article publié (même adresse, même `publie_le`) ; verrou de version (409).
- **Retrait :** retirer → 404 public ; republier → même adresse.
- **Suppression :** d'un brouillon (204), et refusée après publication (409).
- **Une :** choix, remplacement, retrait, 404 et 422, libération quand l'article choisi est dépublié ou retiré par
  l'élève, et repli sur le dernier publié.
- **Lecture publique :** `GET /articles` avec `taille`, `une` en page 1 seulement, sans doublon, et filtre par axe.
- **Commentaires et partages** sur un article de l'équipe.
- **Non-régression :** `test_articles*.py`, `test_moderation*.py`, `test_commentaires*.py` et `test_partages*.py`
  restent verts. Le découpage de `approuver` est couvert par les tests existants.
- **Migration :** `upgrade` puis `downgrade` sur une base vide et sur une base avec une une.

**Site** (Vitest) :

- le magazine avec 0, 1 et 13 articles, et le filtre d'axe ;
- l'accueil avec 0, 2 et 7 articles (le carrousel est caché sous 3) ;
- l'éditeur en nature `equipe` : « Publier » avec le droit, « Envoyer en relecture » sans ;
- le test des messages : clés présentes dans les trois langues, et clés supprimées absentes.

**Navigateur :**

- écrire et publier un article de l'équipe ;
- le voir à la une sur l'accueil et le magazine ;
- filtrer par axe ;
- vérifier la redirection `/articles` ;
- vérifier l'affichage à 375 px et la navigation au clavier sur `/admin/articles`.

## Risques

- **Découpage de `approuver`.** C'est le cœur du moteur, utilisé par sept types. Les tests existants le couvrent ;
  l'extraction est faite sans changer le comportement, dans un commit à part, la suite complète passée avant d'ajouter
  le nouveau type.
- **Accueil.** Il dépend maintenant de l'API pour la section Actualités. En cas d'échec, le chargeur renvoie `null`
  et la section affiche son état vide, sans faire tomber la page.
- **Contenu à la mise en ligne.** Sans aucun article publié en production, le magazine et l'accueil afficheront
  l'état vide. L'équipe doit publier quelques articles avant ou juste après le déploiement : c'est à noter dans
  `TASKS.md`.
- **Liens existants.** Les liens vers `/articles` venus de l'extérieur restent valides grâce à la redirection 301.

## Écarts à l'implémentation (2026-12-02)

- **Republier.** Pas de route `/republier` : `POST /admin/articles/{id}/publier` remet aussi en ligne un article retiré,
  à la même adresse.
- **Une facultative.** `GET /articles` ne sépare la une que sur demande (`une=true`) : les autres appelants gardent la
  liste d'avant. Le magazine la demande sur chaque page, pour qu'aucun article ne se répète.
- **Pages traduites.** `/articles` reste dans `PAGES_TRADUITES`, pour que `/en/articles` et `/de/articles` redirigent
  vers le magazine.
- **Table de la une.** `choisi_par_id` est en `ON DELETE SET NULL`, comme pour `etat_site`, et `id` est un `integer`.
- **Journal.** La création et la modification d'un article de l'équipe sont journalisées
  (`article_equipe_cree`, `article_equipe_modifie`).
