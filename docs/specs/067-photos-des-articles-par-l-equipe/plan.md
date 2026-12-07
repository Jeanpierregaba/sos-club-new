# 067 — Plan technique

## Approche

On réutilise le moteur des photos de la spec 024 (`app/moderation/photos.py`) en lui faisant porter ses opérations sur
une **version donnée** au lieu d'ouvrir lui-même la version de travail de l'auteur. Un nouveau module
`app/moderation/photos_equipe.py` choisit cette version selon l'état de l'article, puis délègue :

- **article en attente** : la version soumise (`version_travail_id`, état `soumise`) est modifiée sur place. C'est la
  version que l'approbation publiera, et aucune décision n'a encore été prise dessus.
- **article publié, sans version de travail** : une nouvelle version est créée à partir de la version en ligne (texte
  et photos, par `ouvrir_revision` de `moderation/service.py`). Le changement s'y applique, elle passe `approuvee` et devient la version en
  ligne dans la même transaction. On ne passe pas par `mettre_en_ligne` : il refuserait l'auteur suspendu et
  relancerait les points et les crochets de publication, alors qu'il ne s'agit que d'une révision des photos.
- **tout autre état** : refus 409 (voir la spec).

Pourquoi pas une modification sur place de la version en ligne : une version approuvée reste telle qu'elle a été
publiée (historique, comparaison dans l'aperçu de modération). Une nouvelle version garde cette règle et ne coûte
qu'une ligne plus les placements.

Les accès reprennent `decisions._a_decider` : verrou, périmètre DRE (404 hors périmètre), droit « approuver » sur le
type (403), interdiction sur son propre contenu (403), contrôle de version (409). Seuls les types `article` et
`actualite` sont acceptés (404 sinon).

Décision structurante (l'équipe modifie le contenu d'un auteur et publie sans repasser par la file) : **ADR-0019**.

## Fichiers touchés

API :

- `backend/app/moderation/photos.py` : `ajouter`, `modifier` et `retirer` reçoivent la version cible ; `remplacer`
  est ajouté (nouvelle photo au rang, à la couverture et à la légende de l'ancienne, ancienne retirée, en une
  transaction). Le paramètre `version=` est facultatif : sans lui, le moteur ouvre la version de travail de l'auteur
  comme avant, et `articles/service.py` ne change pas.
- `backend/app/moderation/photos_equipe.py` (nouveau) : `version_cible`, `ajouter`, `remplacer`, `modifier`, `retirer`,
  la publication de la révision, la notification sans doublon et le journal.
- `backend/app/moderation/router.py` : les routes ci-dessous, avec `Decideur`.
- `backend/app/moderation/schemas.py` : `ApercuModeration` gagne `photos_modifiables: bool`, vrai si l'état le permet
  et si le collaborateur peut décider de ce type (sans l'auteur lui-même).
- `backend/app/moderation/decisions.py` : `apercu` remplit `photos_modifiables`.

Site :

- `src/lib/api/client.ts` : `equipeAjouterPhoto`, `equipeRemplacerPhoto`, `equipeModifierPhoto`, `equipeRetirerPhoto`
  (elles renvoient l'`ApercuModeration` à jour), puis `npm run api:types`.
- `src/components/articles/Photos.tsx` : une galerie générique `GaleriePhotos` reçoit ses opérations (`envoyer`,
  `modifier`, `retirer`, `remplacer?`, `url`) ; `Photos` en est l'adaptateur de l'auteur. L'éditeur de l'auteur garde son comportement. « Remplacer » ne s'affiche que si
  l'adaptateur le fournit.
- `src/routes/_connecte/admin/moderation.tsx` : dans l'aperçu, le bloc Photos devient la `GaleriePhotos` de l'équipe quand `photos_modifiables` est vrai. Sinon, l'affichage actuel (avec la comparaison soumise / en ligne)
  reste.
- `src/lib/admin.ts` (libellés du journal) : `photo_remplacee`, et la mention « par l'équipe » pour les actions
  faites depuis la modération.

Docs : `docs/decisions/0019-photos-modifiees-par-l-equipe.md`, `TASKS.md`.

## Données

Aucune migration. `photo.auteur_id` vaut le collaborateur pour une photo qu'il ajoute ; l'attestation est copiée
comme pour l'auteur. La version publiée par l'équipe est une `version_contenu` ordinaire (`approuvee`).

## API / interfaces

Sous `/admin/moderation/{contenu_id}`, droit « Modération : approuver » :

| Route                                | Corps                                                                      | Réponse            |
| ------------------------------------ | -------------------------------------------------------------------------- | ------------------ |
| `POST /photos`                       | multipart : `fichier`, `version`, `attestation`, `legende?`, `couverture?` | `ApercuModeration` |
| `POST /photos/{photo_id}/remplacer`  | multipart : `fichier`, `version`, `attestation`, `legende?`                | `ApercuModeration` |
| `PATCH /photos/{photo_id}`           | JSON `PhotoModification` (version, légende, couverture, ordre)             | `ApercuModeration` |
| `DELETE /photos/{photo_id}?version=` | —                                                                          | `ApercuModeration` |

Notification : type `{type}_photos_equipe`, titre « L'équipe des Clubs Santé a modifié les photos de ton article
« Titre ». » (« de l'actualité » pour une actualité), lien `type_contenu.lien_auteur`, destinataires du type en plus
de l'auteur. Aucune nouvelle notification tant qu'une notification non lue du même type et du même lien existe.

Journal : `photo_ajoutee`, `photo_remplacee` (détails : ancienne et nouvelle photo), `photo_retiree` et
`photo_modifiee` (détails : les champs changés, sans le texte), avec `details.par_equipe = true`.

## Dépendances

Aucune.

## Sécurité

- Droit vérifié dans l'API sur chaque route, pour la ressource (ADR-0003) : `_a_decider`.
- Taille, format et contenu de l'image contrôlés par `photo_recue` et `images.preparer` (ré-encodage WebP, métadonnées
  supprimées), comme pour l'auteur.
- L'attestation de consentement est obligatoire et conservée avec la photo (Q8, `docs/RULES.md`).
- Rien de public sans modération : une photo ajoutée par l'équipe est déjà le fait d'un modérateur habilité.
- Aucune donnée d'élève exposée en plus : la photo n'affiche pas son auteur.

## Tests

`backend/tests/test_moderation_photos_equipe.py` (écrit avant le code, partie critique : droits et publication) :

- ajout sur un article en attente, puis approbation : la photo est publiée ;
- ajout, remplacement et retrait sur un article publié : page publique à jour, adresse, date et points inchangés,
  ancienne version dans l'historique ;
- remplacement : rang, couverture et légende repris ; l'ancienne photo n'est plus servie publiquement ;
- actualité de club, article d'encadrant ;
- refus : sans droit (403), hors DRE (404), propre contenu (403), version périmée (409), brouillon après publication,
  à corriger, refusé, dépublié (409), sans attestation (422), 6e photo (409), type non article (404) ;
- auteur suspendu : changement accepté sur l'article publié ;
- notification unique tant que non lue, et journal ;
- l'auteur lit une photo ajoutée par l'équipe.

Non-régression : `test_articles_photos*` (l'auteur) passent sans changement.

Site : `Photos.test.tsx` (mode équipe : « Remplacer » présent, attestation exigée) et un test de l'aperçu de
modération (actions visibles seulement avec `photos_modifiables`).

## Risques

- **Cache public d'un an** des photos : une photo retirée reste dans le cache des navigateurs qui l'ont déjà vue. L'API
  ne la sert plus. Accepté : c'est déjà le cas pour une dépublication.
- **Refactor du moteur des photos** : le risque est de changer le comportement de l'auteur. Les tests existants
  servent de filet, et l'auteur appelle le moteur sans version, comme avant.
- **Concurrence avec l'auteur** : l'article est verrouillé (`with_for_update`) et la version contrôlée. Un auteur qui
  retire son article de la file pendant un ajout fait échouer l'un des deux avec un 409 clair.
