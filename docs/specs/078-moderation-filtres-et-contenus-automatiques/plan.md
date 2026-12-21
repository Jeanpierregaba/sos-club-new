# 078 — Plan technique

## Approche

Le registre des types sait déjà qu'un type paraît d'office (`publication_d_office`, ADR-0018). Ce réglage devient la
seule source de « silencieux » : compteurs et files l'utilisent, sans liste de types écrite en dur. Le partage prend ce
réglage. Les filtres reprennent les composants du journal d'audit (spec 076), rendus communs.

## Fichiers touchés

**API**

- `app/moderation/types.py` : `types_d_office()` ; un type d'office peut créditer lui-même (`crediter` accepte un
  valideur absent) ; `retrait_par_approbation`, pour retirer un partage avec « partages : approuver » ;
  `republication` (faux pour un partage).
- `app/moderation/file.py` (créé) : la file, ses filtres, son tri, ses pages et les compteurs, sortis de
  `decisions.py` (638 lignes).
- `app/moderation/{router,schemas,decisions,retires}.py` : paramètres, page, crédit sans modérateur, pas de
  republication d'un partage.
- `app/partages/{service,schemas}.py` : publication d'office, retrait qui annule les points, état « retiré », clé
  propre à une nouvelle déclaration après un retrait.
- `app/admin/tableau_de_bord.py` : l'indicateur ignore les types d'office.

**Site**

- `src/components/admin/filtres/` (créé) : recherche, liste, établissement et pastilles, extraits de
  `FiltresJournal.tsx`, qui les utilise.
- `src/components/admin/moderation/FiltresModeration.tsx` (créé) ; `src/lib/moderation.ts` : lecture de l'adresse,
  paramètres de l'API, types par onglet.
- `src/routes/_connecte/admin/moderation.tsx` : onglet, filtres, pages, textes.
- `src/components/partages/{PartagerArticle,MesPartages,ApercuPartage}.tsx` : textes et état « Retiré ».
- `src/lib/admin.ts` : libellés `partage_publie_d_office` et `partage_depublie` du journal.

**Documents** : ADR-0023 (partages validés d'office), notes dans ADR-0009 et 0018, PRD (Q23, barème), spec 044.

## Données

Aucune migration. Une déclaration faite après un
retrait porte la clé `<clé>:<contenu>` au registre, car la première clé reste prise par la ligne annulée.

## API / interfaces

`GET /admin/moderation` : `q`, `automatiques` (faux par défaut), `iesg`, `etablissement`, `version`
(`premiere|nouvelle`), `photos` (`avec|sans`), `ordre` (`recent|ancien`), `page` ; `profil` accepte aussi
`collaborateur` et `visiteur`. La réponse porte `page` et `par_page`. `PartageAuteur.etat` gagne `retire`.

## Dépendances

Aucune. L'extension `unaccent` est déjà installée (spec 076).

## Sécurité

- Le périmètre DRE reste posé avant tout filtre ; les droits ne changent pas.
- Points : tout passe par le domaine `points` (`crediter`, `annuler`), dans la transaction de la décision.
- Le lien d'un partage reste privé : son auteur et les modérateurs.

## Tests

Écrits avant le code pour les points (docs/TESTING.md) : crédit d'office, concurrence, retrait, second retrait,
nouvelle déclaration, droits et DRE. Puis compteurs, files, chaque filtre, tri et pages. Site : lecture de l'adresse,
filtres, pastilles, textes des partages. Vérification au navigateur, 375 px et ordinateur.

## Risques

- **Faux liens** : risque accepté dans la spec ; le retrait annule les points.
- **Semestre clôturé entre le gain et le retrait** : l'annulation suit la règle des certificats, dans le semestre en
  cours ; un classement clôturé reste figé.
