# 069 — Plan technique

## Approche

Deux parties indépendantes, livrées dans cet ordre : la publication directe (petite, sans migration), puis les
annonces (nouveau domaine, une migration).

- **Publication directe** : une transition de plus dans `bibliotheque/gestion.py`, de `brouillon` à `publie`. Elle
  reprend les vérifications de `soumettre` et les effets d'`approuver`. Une nouvelle route est réservée au super
  administrateur par `exiger_super_admin_pour`, comme les zones déjà réservées. L'exception « contributeur » d'
  `approuver` tombe pour le super administrateur. La règle à deux personnes de la spec 028 devient une règle à deux
  personnes **sauf pour le super administrateur** ([ADR-0021](../../decisions/0021-annonces-et-publication-directe.md)).
- **Annonces** : un domaine `backend/app/annonces/` avec une table, des images préparées par `fichiers.images`
  (WebP, sans métadonnées) et rangées dans le stockage existant, comme les couvertures de la bibliothèque. L'annonce
  en cours se calcule à la lecture (`debut <= maintenant < fin`, la plus récente), sans tâche planifiée. Côté site,
  un composant monté une fois dans `__root.tsx` interroge l'API publique au premier rendu côté navigateur.

## Fichiers touchés

### A. Publication directe

API :

- `backend/app/bibliotheque/gestion.py` :
  - `_publiable(ressource)` est extrait de `soumettre` (PDF déposé, couverture d'un magazine) ;
  - `_publier(ressource, acces, entree)` est extrait d'`approuver` ;
  - nouvelle fonction `publier_directement(db, acces, id, entree, ip)` : verrou, `_brouillon`, `_publiable`,
    `_publier`, puis le journal `bibliotheque_publiee_directement` ;
  - dans `approuver`, le refus `Refuse` est levé seulement si `not acces.collaborateur.super_admin`.
- `backend/app/bibliotheque/router_gestion.py` : `POST /admin/bibliotheque/{id}/publier`, protégé par
  `exiger_super_admin_pour("bibliotheque:publier")`, qui prend le corps `Approbation` et répond `RessourceGestion`.
- `backend/app/bibliotheque/schemas.py` : `RessourceGestion.publication_directe: bool`, vrai pour le super
  administrateur. Le site n'a pas besoin de deviner.
- `backend/tests/test_bibliotheque_gestion.py` (ou le fichier existant de la spec 028) : critères A.

Site :

- `src/lib/api/client.ts` : `publierRessourceDirectement(id, approbation)`.
- `src/routes/_connecte/admin/bibliotheque.$id.tsx` :
  - le bouton « Publier directement » apparaît sur un brouillon si `ressource.publication_directe` ;
  - la fenêtre de l'approbation est réutilisée, avec un titre adapté ;
  - « Publier » n'est plus grisé pour le super administrateur, et le message sur la contribution ne s'affiche plus
    pour lui.
- Test du composant ou de la route, selon ce qui existe déjà pour cette page.

### B. Annonces

API, créés :

- `backend/app/annonces/models.py` : la table `annonce` (voir Données).
- `backend/app/annonces/schemas.py` : `AnnonceEntree` (titre, texte_alternatif, lien, debut, fin, version
  facultative), `AnnonceAdmin`, `ListeAnnonces`, `AnnoncePublique` (id, image, texte_alternatif, lien, version).
  Les règles de validation :
  - titre de 3 à 120 caractères ;
  - texte alternatif de 5 à 300 caractères ;
  - lien de 500 caractères au plus, qui commence par `/` (mais pas par `//`) ou par `https://` ;
  - `fin > debut`.
- `backend/app/annonces/service.py` :
  - `lister`, `creer` (multipart : champs et image), `modifier` (contrôle de version), `remplacer_image`,
    `arreter`, `supprimer` ;
  - `en_cours(db)` pour le public ;
  - écriture et effacement des fichiers comme `bibliotheque._remplacer` et `_effacer` : le nouveau fichier est
    écrit avant la validation, l'ancien est effacé après.
- `backend/app/annonces/router.py` :
  - public : `GET /api/annonces/en-cours` renvoie `AnnoncePublique | None` ;
  - public : `GET /api/annonces/{id}/image/{taille}` sert l'image seulement si l'annonce est en cours, sinon 404 ;
    en-têtes `nosniff` et `Cache-Control: no-store`, comme les couvertures ;
  - admin : `/api/admin/annonces`, avec `GET`, `POST` (multipart), `PUT /{id}`, `PUT /{id}/image`,
    `POST /{id}/arreter`, `DELETE /{id}?version=`, et `GET /{id}/image/{taille}` pour l'aperçu quel que soit l'état.
- `backend/alembic/versions/<rev>_annonces.py` : la table, sur la tête `52e45323c303`.
- `backend/tests/test_annonces.py` : critères B côté API.

API, modifiés :

- `backend/app/admin/catalogue.py` : le module `"annonces": ("Annonces", (C, CR, M))`. `CR` et `M` sont sensibles
  (double authentification), car ils publient sur tout le site sans relecture.
- `backend/app/main.py` : inclure les deux routeurs.
- `backend/app/maintenance/dependances.py` : rien à changer, la maintenance bloque déjà toute l'API publique.

Site, créés :

- `src/components/annonces/PopupAnnonce.tsx` :
  - un composant client seulement, monté dans `__root.tsx` ;
  - il ne s'affiche pas si le chemin, sans le préfixe de langue, commence par `/admin`, `/connexion`,
    `/inscription`, `/activation`, `/mot-de-passe-oublie`, `/mot-de-passe`, `/courriel`, `/maintenance` ou
    `/site-officiel` (`src/lib/annonces-popup.ts`) ;
  - l'image est téléchargée une fois (`fetch`, puis adresse `blob:`) et décodée avant l'ouverture ;
  - il charge `GET /api/annonces/en-cours` une fois et lit `sessionStorage["annonce-vue"]`, qui vaut
    `<id>:<version>` ;
  - il affiche un `Dialog` (Radix, déjà dans `src/components/ui/dialog.tsx`), avec l'image dans 90vh et 90vw en
    `object-contain`, et le texte alternatif sur l'image ;
  - « En savoir plus » : navigation dans le site pour un lien interne (qui commence par `/`, sans `//` ni `\`), sauf
    Ctrl ou Cmd-clic ; `<a target="_blank" rel="noopener noreferrer">` pour un lien externe, annoncé « nouvel
    onglet » aux lecteurs d'écran ;
  - à la fermeture, il note la version vue ; une erreur de chargement ou d'image ne montre rien.
- `src/components/annonces/PopupAnnonce.test.tsx`, `src/lib/annonces-popup.test.ts`.
- `src/routes/_connecte/admin/annonces.tsx` : liste et formulaire de création et de modification, dans une
  fenêtre ; aperçu de l'image ; « Arrêter maintenant » ; « Supprimer » avec confirmation.
- `src/components/annonces/ChampsAnnonce.tsx` et son test ; `src/lib/annonces-admin.ts` (saisie à l'heure de
  Lomé, états) et son test.

Site, modifiés :

- `src/routes/__root.tsx` : `<PopupAnnonce />` à côté de `<SuiviActivite />`.
- `src/routes/_connecte/admin.tsx` : entrée « Annonces » du menu, si `peut(admin, "annonces", "consulter")`.
- `src/lib/api/client.ts` et `schema.gen.ts` (régénéré) : fonctions et types des annonces.
- `messages/fr.json`, `en.json`, `de.json` : `annonce_popup_titre` (titre du popup pour les lecteurs
  d'écran : « Annonce »), `annonce_popup_fermer`, `annonce_popup_en_savoir_plus`, `annonce_popup_nouvel_onglet`. Les textes de l'admin restent en français dans le code, comme
  le reste de l'admin.

### Documentation

- `docs/decisions/0021-annonces-et-publication-directe.md` : nouvel ADR.
- `docs/SECURITY.md` : la ligne sur les PDF dit « publiés à deux personnes, ou par le super administrateur, avec
  validateur nommé » ; la ligne sur les uploads ajoute les images d'annonces.
- `docs/specs/028-bibliotheque/spec.md` : une note renvoie vers l'ADR-0021.

## Données

Table `annonce` :

| Colonne                 | Type                                    | Note                                                      |
| ----------------------- | --------------------------------------- | --------------------------------------------------------- |
| `id`                    | UUID                                    | clé                                                       |
| `titre`                 | varchar(120)                            | pour l'équipe seulement                                   |
| `texte_alternatif`      | varchar(300)                            |                                                           |
| `lien`                  | varchar(500) null                       |                                                           |
| `debut`, `fin`          | timestamptz                             | contrainte `fin > debut` ; index sur `(debut, fin)`       |
| `image_grande`          | varchar                                 | clé de stockage                                           |
| `image_vignette`        | varchar                                 | clé de stockage                                           |
| `version`               | integer, défaut 1                       | +1 à chaque modification ; contrôle de version de l'admin |
| `cree_par`              | UUID null, FK `utilisateur`, `SET NULL` |                                                           |
| `cree_le`, `modifie_le` | timestamptz                             |                                                           |

La version publique est `version`. Elle change à chaque modification, donc aussi quand seule la date de fin change.
Le popup peut alors revenir une fois de plus dans la même visite : c'est acceptable et plus simple qu'une version à
part.

## API

| Méthode | Route                                     | Droit                | Réponse                     |
| ------- | ----------------------------------------- | -------------------- | --------------------------- |
| POST    | `/api/admin/bibliotheque/{id}/publier`    | super administrateur | `RessourceGestion`          |
| GET     | `/api/annonces/en-cours`                  | public               | `AnnoncePublique` ou `null` |
| GET     | `/api/annonces/{id}/image/{taille}`       | public, si en cours  | image WebP                  |
| GET     | `/api/admin/annonces`                     | annonces : consulter | `ListeAnnonces`             |
| POST    | `/api/admin/annonces`                     | annonces : créer     | 201 `AnnonceAdmin`          |
| PUT     | `/api/admin/annonces/{id}`                | annonces : modifier  | `AnnonceAdmin`              |
| PUT     | `/api/admin/annonces/{id}/image`          | annonces : modifier  | `AnnonceAdmin`              |
| POST    | `/api/admin/annonces/{id}/arreter`        | annonces : modifier  | `AnnonceAdmin`              |
| DELETE  | `/api/admin/annonces/{id}?version=`       | annonces : modifier  | 204                         |
| GET     | `/api/admin/annonces/{id}/image/{taille}` | annonces : consulter | image WebP                  |

Journal : `annonce_creee`, `annonce_modifiee` (noms des champs changés), `annonce_image_remplacee`,
`annonce_arretee`, `annonce_supprimee`.

Les routes `/api/admin/annonces` exigent le niveau national (`national=True`), comme les articles de l'équipe.

## Dépendances

Aucune nouvelle. Pillow, le stockage et le `Dialog` de Radix sont déjà dans le projet.

## Risques

- **Image lourde sur réseau lent** : la grande taille fait 1 600 px au plus et est en WebP à qualité 80. Sur mobile,
  on charge la grande taille, la vignette ne servant qu'à la liste de l'admin. Le popup ne s'ouvre qu'une fois
  l'image chargée, pour ne pas montrer une fenêtre vide.
- **Popup gênant** : une seule fois par visite, jamais dans l'admin ni sur les pages de connexion. Il est fermable au
  clavier et au clic.
- **Publication directe sans second regard** : elle est limitée au super administrateur, journalisée, et le
  validateur médical reste nommé. Risque accepté, consigné dans l'ADR-0021.
