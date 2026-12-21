# 0009 — Moteur commun de modération et notifications internes

- **Statut** : Proposé
- **Date** : 2026-11-07

## Contexte

Tout ce qu'un élève, un président ou un encadreur publie passe par une modération avant d'être visible (PRD,
« Modération et publications ») : articles (R6), commentaires (R7), actualités du club (R8), rapports (R12),
plus tard forums et événements. Les règles sont les mêmes partout :

- six états : brouillon, en attente, à corriger, refusé, publié, dépublié ;
- une modification d'un contenu publié reste masquée jusqu'à sa validation, l'ancienne version reste en ligne ;
- quatre décisions (approuver, demander une correction, refuser, dépublier), avec motif sauf pour approuver ;
- un auteur ne décide jamais de son propre contenu ;
- les points ne sont crédités qu'à la première approbation (ADR-0004) ;
- l'auteur reçoit chaque décision sur le site, avec son motif.

Écrire ces règles une fois par type de contenu multiplierait les écarts et les failles.

## Options envisagées

- **Une table par type, avec ses propres états et décisions** : simple pour le premier type, mais chaque
  spec réécrit la file, les versions, les décisions et les notifications. La file centrale de l'admin devient
  une union de requêtes.
- **Un moteur commun : un en-tête `contenu` et des versions `version_contenu`** (retenu). L'en-tête porte le
  type, l'auteur, l'état, le périmètre et la version publiée ; chaque version porte les champs du type en
  JSONB, validés par un schéma Pydantic propre au type. Les décisions sont dans `decision_moderation`.
  Une seule file, une seule machine à états, une seule règle de points.
- **Une bibliothèque de flux de travail** (machine à états générique) : plus de dépendances et de concepts
  pour six états et quatre décisions.

## Décision

Un domaine `moderation` porte la machine à états, les versions, les décisions et la file ; chaque type de
contenu s'y déclare (schéma de ses champs, action du barème, aperçu) et garde ses propres routes. Un domaine
`notifications` écrit les avis internes dans la même transaction que la décision.

## Conséquences

- Les champs d'un type vivent en JSONB : la base ne vérifie pas leur forme, l'API le fait à chaque écriture. Les
  champs à filtrer ou à joindre (axe, adresse publique, parent d'un commentaire) sont des colonnes de l'en-tête.
- Une version soumise ne change plus ; la version approuvée est celle qu'on lit en public. Les versions et les
  décisions ne sont jamais supprimées une fois soumises : elles forment l'historique de modération.
- Le périmètre (DRE de l'établissement de l'auteur) est copié dans l'en-tête à chaque soumission : la file se
  filtre sans jointure par type, et un collaborateur de DRE ne voit que sa région (comme l'ADR-0008, note de la
  spec 018).
- Les décisions se prennent sous verrou de l'en-tête et avec sa version : deux modérateurs simultanés, ou un
  auteur qui modifie pendant la décision, reçoivent un 409.
- Les points passent par `points.crediter` avec la clé `<type>:<contenu>` : une seule ligne par contenu, même
  après une dépublication puis une nouvelle approbation.
- Les notifications n'existent que sur le site (pas d'e-mail ni de SMS aux élèves) ; elles ne contiennent
  jamais un contenu non approuvé destiné à un autre que son auteur.
- Les photos et pièces jointes privées des contenus (spec 024, puis R12) s'attachent aux versions ; leur
  stockage suit l'ADR-0005, sur le disque du VPS au départ.

## Note (2026-11-08, spec 025)

Les commentaires sont le deuxième type du moteur. Ils ont ajouté :

- `contenu.parent_id` : l'article commenté. Un commentaire n'a pas d'adresse publique ; il se lit sous son article.
- Un septième état, `retire` : retiré par son auteur, sans décision de modérateur, hors ligne et hors de la file.
- Des réglages par type dans `TypeContenu`, avec les valeurs de l'article par défaut : `adresse`, `correction`
  (pas de « à corriger » pour un commentaire), `points_permis` (plafond de 5 commentaires rémunérés par jour
  d'envoi, sous le verrou de l'auteur) et `a_la_publication` (notifier l'auteur de l'article).
- La limite de 3 contenus en attente se compte par type.

## Note (2026-11-08, spec 026)

Deux types de plus, au nom d'un club : `actualite` (un article signé du club, sans point) et `fiche_club` (une
proposition de description et d'axes, appliquée à la fiche du club par `a_la_publication`). Ils portent le club
dans `contenu.club_id`. Leur auteur est le président en place : la validation d'une passation transfère
`auteur_id` au successeur, dans la même transaction, ce qui réutilise tel quel le code de rédaction, de photos et
de notification. Le journal garde qui a soumis chaque version. Réglage ajouté : `depublication` (une proposition
de fiche ne se dépublie pas). Un index unique partiel limite à une proposition de fiche en attente par club.

## Note (2026-11-15, spec 038)

Trois types privés : `rapport_activite`, `rapport_mensuel` et `bilan_semestriel`. Approuver un rapport ne le
publie pas : il n'a ni adresse, ni dépublication, ni révision après approbation, et aucune route publique ne lit
ces types. Le moteur gagne deux réglages : `avis_approbation` (« Ton rapport … est approuvé ») et l'approbation
« comme doublon » d'un rapport du même club, qui enregistre le lien et laisse `points_permis` refuser tout crédit.
Ce qui est propre aux rapports (référence, club, date, mois, semestre, doublon) vit dans la table `rapport`, une
ligne par contenu. Leur auteur reste l'auteur historique : la passation de présidence ne les transfère pas.

## Note (2026-11-19, spec 044)

Un type privé de plus : `partage`, la déclaration du partage d'un article sur un réseau social. Comme un commentaire,
il a l'article pour parent (la contrainte devient `contenu_a_un_parent`) et s'envoie en une fois, sans brouillon.
Il ne se corrige ni ne se retire du site : il n'est jamais publié, seulement validé. Décider exige aussi le droit
`partages : approuver` (`domaine_droit`). Le crédit passe par `crediter`, qui choisit l'action selon la nature
(republication ou partage de son propre article) et une clé par article, personne et réseau ; il refuse
l'approbation si l'article a été retiré du site. Un index partiel sur `donnees ->> 'cle_lien'` sert au contrôle des
publications déjà déclarées.

## Note (2026-12-02, spec 061)

Un type de plus : `article_equipe`, l'article de l'équipe nationale, signé « Équipe nationale des Clubs Santé ». Il
se lit comme un article (adresse, photos, commentaires, partages) et ne rapporte aucun point. Deux réglages :

- `collectif` : le contenu appartient à l'équipe. Tout collaborateur qui a le droit « Contenus » le modifie, le plafond
  de la file compte ceux de l'équipe, et le compte de son créateur, désactivé depuis, ne bloque pas sa publication ;
- `domaine_droit="contenus"` : le décider dans la file exige « Contenus : approuver ».

La décision `approuver` est découpée en deux temps : les vérifications (dont « un auteur ne décide jamais de son
propre contenu »), puis `mettre_en_ligne`. De même, `depublier` appelle `retirer_du_site`. La publication directe
d'un article de l'équipe (`POST /admin/articles/{id}/publier`, « Contenus : approuver ») appelle `mettre_en_ligne`
sans passer par la file. Elle est réservée à ce type : la règle reste entière pour tous les contenus des élèves, des
encadreurs et des clubs. La décision reste enregistrée, avec son auteur, dans l'historique et le journal.

L'article à la une tient dans la table `article_a_la_une`, d'une seule ligne. Le crochet `au_retrait` des trois types
d'articles la vide quand l'article choisi quitte le site ; `retirer_definitivement` appelle désormais ce crochet lui
aussi.

## Note (2026-12-10, spec 074)

Un contenu retiré du site (`depublie`) n'est plus une impasse. Depuis l'onglet « Retirés », un collaborateur qui a le
droit d'approuver ce type (et le droit du domaine, pour l'agenda) peut :

- **le republier** : la version retirée (celle de la dernière décision `depublier`, jamais une révision refusée
  depuis) repasse par `mettre_en_ligne`, à la même adresse, sans nouveau point ni nouvelle date de publication. La
  décision enregistrée est `approuver`, sur une version marquée `par_equipe` : l'historique la lit comme une
  republication. L'auteur est prévenu (avis `republie`, sauf pour un article de l'équipe), rien n'est annoncé
  publiquement ;
- **le renvoyer pour correction** : une décision `corriger` avec motif, comme pour un contenu en attente ; l'auteur le
  reprend et le soumet de nouveau ;
- **le modifier**, pour un article ou une actualité seulement (texte et photos) : la modification est un brouillon de
  l'équipe, une `version_contenu` marquée `par_equipe`, à l'état `travail`. Elle n'occupe pas `version_travail_id`
  (la place de l'auteur), l'auteur ne la voit jamais, et elle ne part en ligne qu'à la republication. L'équipe peut
  l'abandonner ; si l'auteur reprend son contenu entre-temps, elle est abandonnée d'office (journalisé). Le brouillon
  fait avancer le verrou de version du contenu sans changer sa date de modification.

Si l'auteur préparait déjà une nouvelle version au moment du retrait, seul le renvoi pour correction reste possible,
pour ne jamais écraser son travail.

## Note (2026-12-21, spec 078)

Le partage rejoint le commentaire parmi les types publiés d'office ([ADR-0023](0023-partages-valides-d-office.md)).
`publication_d_office` décide seul de ce qui est « à modérer » : ces types ne sont ni dans la file, ni dans la pastille
du menu, ni dans les compteurs du tableau de bord, et se lisent dans l'onglet « Commentaires et partages ». Trois
réglages de plus :

- `crediter` reçoit un modérateur absent (`None`) quand le type est publié d'office ;
- `retrait_par_approbation` : « <domaine> : approuver » suffit pour retirer, quand le domaine n'a pas de « dépublier » ;
- `republication` : faux pour un partage, dont le retrait a annulé les points.

La file, ses filtres et ses compteurs sont dans `moderation/file.py`, séparés des décisions. Elle va du plus récent au
plus ancien par défaut, par pages de 50.
