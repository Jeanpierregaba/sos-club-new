# Plan — 076

## Décision : le contexte se calcule à la lecture

Le journal ne stocke que `cible_type`, `cible_id`, `perimetre` (une DRE) et `details`. L'établissement, l'IESG, la
personne et le club concernés se **déduisent à la lecture**, par jointures depuis la cible :

| `cible_type`        | Personne concernée         | Club                  | Établissement                          |
| ------------------- | -------------------------- | --------------------- | -------------------------------------- |
| `utilisateur`       | la cible                   | —                     | celui de l'élève ou de l'encadrant     |
| `collaborateur`     | le compte du collaborateur | —                     | —                                      |
| `adhesion`          | l'élève de l'adhésion      | le club               | celui du club                          |
| `club`              | —                          | la cible              | celui du club                          |
| `contenu`           | l'auteur                   | `contenu.club_id`     | celui du club, sinon celui de l'auteur |
| `forum`             | —                          | `forum.club_id`       | celui du club                          |
| `genie_inscription` | —                          | `inscription.club_id` | celui du club                          |
| `rattachement`      | l'encadrant                | le club               | celui du club                          |
| `etablissement`     | —                          | —                     | la cible                               |
| autres              | —                          | —                     | —                                      |

L'IESG et la DRE suivent l'établissement ; sans établissement, la DRE vient de `perimetre`.

Pourquoi à la lecture plutôt qu'écrit avec l'entrée :

- **Aucune migration de données** : les 12 000 entrées existantes gagnent leur contexte d'un coup. Le journal reste en
  ajout seul, avec son déclencheur (un rattrapage écrit exigerait de le lever) ;
- **Aucun des 170 appels à `journaliser` ne change** ;
- **Les fusions d'établissements (spec 042) et les effacements de comptes (spec 063) sont suivis d'office** : un
  compte effacé n'expose plus de nom par le journal.

Le prix : une entrée affiche l'établissement **actuel** de la personne ou du club, pas celui du jour de l'action. Les
changements d'établissement restent dans les détails « avant / après » des entrées qui les tracent. Le volume
(12 000 lignes, environ 150 000 par an) se filtre sans peine par jointures indexées. Si le journal grossit trop, une
table de contexte remplie à l'écriture pourra venir plus tard, sans changer l'API.

La règle du tableau vit dans un seul module, testé type par type. Un test vérifie que chaque `cible_type` écrit dans
le code y figure, ou figure dans la liste des types sans contexte.

## Base

- Migration `a7c31e5f0b76` : `CREATE EXTENSION IF NOT EXISTS unaccent`, pour une recherche insensible aux accents
  (fournie par l'image PostgreSQL ; l'utilisateur de la base de production peut la créer, vérifié le 2026-12-18).
- Aucune colonne, aucun changement de `journal_audit`.

## API

- `backend/app/admin/journal_contexte.py` (nouveau) : la requête de contexte, une sous-requête SQLAlchemy (jointures
  externes selon `cible_type`). `cible_id` est converti en UUID seulement pour le type attendu et s'il est bien écrit
  (`pg_input_is_valid`), pour que chaque table soit lue par sa clé : une page de 50 entrées se lit en 5 à 7 ms sur les
  12 000 entrées de la production, JIT coupé ; un filtre de contexte, qui parcourt tout le journal, en 60 ms.
  Elle suit deux fusions d'établissements de suite. Elle donne pour chaque entrée :
  - le profil de l'auteur ;
  - la personne concernée : id, profil, libellé « Prénom Nom », pseudonyme d'un élève, « Compte effacé » ;
  - le club : id, nom ;
  - l'établissement, l'IESG et la DRE (id, nom ; code de la DRE) ;
  - le libellé de la cible : titre d'un contenu (sa dernière version), nom d'un forum, d'un club, d'un
    établissement.
- `backend/app/admin/service_journal.py` (nouveau), appelé par la route actuelle `GET /api/admin/journal` :
  - nouveaux paramètres : `q`, `profil_auteur` (`eleve`, `encadreur`, `admin`, `visiteur`, `invite`, `aucun`),
    `profil_concerne`, `dre` (code), `iesg`, `etablissement`, `club`, `concerne` (la personne), `cible_type` et
    `cible_id` ; `action` se répète (le site envoie les actions d'une catégorie) ;
  - `q` : 2 à 100 caractères, `unaccent(lower(…)) LIKE` sur l'auteur, l'identifiant et le pseudonyme du concerné,
    le club, l'établissement, le libellé de la cible et les valeurs de `details`, sans leurs clés ;
  - les paramètres actuels (`auteur`, `action`, `depuis`, `avant`, pagination) sont gardés ;
  - le filtre DRE garde aussi les entrées sans établissement dont `perimetre` vaut ce code ;
  - performances, mesurées en lecture seule sur la production (12 000 entrées) : sans filtre de contexte, le journal
    seul compte et choisit la page ; avec, le contexte se calcule en un passage (CTE `MATERIALIZED`, environ 70 ms) ;
    le contexte complet ne se lit que pour les 50 lignes de la page (environ 12 ms). `SET LOCAL jit = off` : les
    estimations faussées par les jointures sur expressions déclenchaient une compilation JIT de 3 secondes.
- `OperationJournal` (nouveau, hérite d'`EvenementJournal`, gardé tel quel pour l'historique d'un inscrit et le
  tableau de bord) : `auteur_profil`, `concerne`, `club`, `etablissement`, `iesg`, `dre` et `cible_libelle`.
- `GET /api/admin/journal/{id}` (nouveau, même droit) : l'entrée et son contexte, plus :
  - `references` : le libellé des identifiants connus dans `details` (`club_id`, `etablissement_id`, `forum_id`,
    `utilisateur_id`…) ;
  - `adresse_ip`, seulement si `acces.collaborateur.super_admin`, sinon vide ;
  - 404 « Cette opération n'existe pas. ».
- Les catégories d'actions vivent dans le site (`src/lib/journal.ts`, règles ordonnées, la première qui reconnaît
  l'action gagne) : le site envoie à l'API la liste des actions de la catégorie, par `action` répété.
  `src/test/journal.test.ts` vérifie déjà que chaque action écrite par l'API a son libellé ; il vérifie aussi sa
  catégorie.

## Site

- `src/routes/_connecte/admin/journal.tsx` :
  - `validateSearch` gagne `q`, `categorie`, `profil_auteur`, `profil_concerne`, `dre`, `iesg`, `etablissement`,
    `cible_type`, `cible_id` et `entree` ;
  - la recherche est déclenchée 300 ms après la frappe, ou par Entrée ;
  - les filtres viennent d'un composant `FiltresJournal` (nouveau, `src/components/admin/journal/`), repliés sous
    un bouton « Filtres (n) » sur un téléphone ; la fiche, de `FicheJournal` ;
  - au-dessus de la liste : le total et les pastilles des filtres actifs, avec « Tout effacer » ;
  - nouvelles colonnes « Concerné » et « Établissement » ; une ligne entière s'ouvre à la souris, et au clavier par
    le nom de l'action, un bouton (« … : voir le détail ») ; le nom de l'auteur filtre ;
  - la fiche est un `Sheet` (shadcn, déjà présent), chargé par `chargerEntreeJournal(id)` quand `entree` est dans
    l'adresse ; fermée, elle rend la main au bouton de sa ligne et revient en arrière dans l'historique (sauf ouverte
    par une adresse partagée) ; un filtre de la liste ne la ferme pas, un lien de la fiche si.
- DRE, IESG et établissement : la DRE et l'IESG se choisissent dans des listes (annuaire public
  `/api/referentiel/annuaire`, gardé par le navigateur le temps d'une visite, jamais par le serveur du site) ; l'établissement par une recherche dans
  `/api/referentiel/etablissements`, limitée à la DRE ou l'IESG choisie (établissements actifs seulement : un
  établissement fusionné se retrouve par celui qui l'a remplacé).
- `src/lib/journal.ts` : catégories, libellés des profils, des types de cible et des clés de détails, liens de la
  fiche, lecture de l'adresse (`lireRecherche`, une valeur invalide est ignorée, une recherche de moins de
  2 caractères aussi) et paramètres de l'API. Le nom de l'établissement choisi se lit dans les lignes affichées,
  jamais dans l'adresse.
- Liens de la fiche : `inscrits/$id` pour la personne concernée (ni collaborateur, ni joueur invité, ni compte
  effacé) ; selon le type de la cible : `collaborateurs/$id`, `forums/$id`, `quiz/$id`, `bibliotheque/$id`,
  `genie-imhotep/$editionId`. Les contenus n'ont pas de lien (l'identifiant de la page dépend de leur type).
- `npm run api:types` après l'export OpenAPI.

## Tests

- `backend/tests/test_journal_audit.py` (étendu ou nouveau `test_journal_detaille.py`) :
  - contexte de chaque type du tableau (personne, club, établissement, IESG, DRE) ;
  - chaque filtre seul, puis combinés ;
  - recherche avec accents et majuscules ;
  - DRE par `perimetre` ;
  - compte effacé, cible supprimée ;
  - établissement fusionné ;
  - fiche : 404, `adresse_ip` absente hors super-administrateur, présente sinon ;
  - droits : 403 sans le droit ou hors périmètre national ;
  - le journal n'est jamais modifié ;
  - tous les `cible_type` et toutes les actions du code ont leur règle et leur catégorie.
- `src/components/admin/journal/FiltresJournal.test.tsx` : les pastilles, « Tout effacer », la recherche différée,
  l'IESG limitée à la DRE ; `FicheJournal.test.tsx` : contenu, adresse réseau, compte effacé, 404, panne ;
  `src/lib/journal.test.ts` : lecture de l'adresse, paramètres, liens.
- e2e `e2e/admin-journal.spec.ts` (comptes `e2e.journal.*`, téléphone et ordinateur) : chercher, filtrer par
  profil, ouvrir une ligne à la souris et au clavier, Échap, « Toutes ses opérations », « Tout effacer »,
  `?entree=` inconnue, recherche sans résultat. La base e2e n'a pas de club : le filtre par établissement est
  couvert par les tests de l'API.

## Documentation

- Spec 015 : le journal renvoie à la 076.
- `docs/SECURITY.md` : l'adresse réseau du journal n'est visible que d'un super-administrateur.
- `TASKS.md`.
