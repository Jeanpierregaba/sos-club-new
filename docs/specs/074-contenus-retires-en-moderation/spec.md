# 074 — Contenus retirés : modifier, republier ou renvoyer pour correction

## Objectif

Dans le module de modération, un contenu retiré du site (onglet « Retirés ») n'a plus aucune action : l'équipe ne
peut ni le remettre en ligne, ni le renvoyer à son auteur, ni le corriger elle-même. Cette spec lui donne trois
actions, pour réparer un retrait par erreur ou un contenu qu'un petit changement rend publiable.

## Comportement attendu

Sur la fiche d'un contenu retiré, un collaborateur qui peut décider de ce type de contenu (droit « Modération :
approuver », plus le droit de l'agenda pour un événement) voit :

1. **Modifier** (articles et actualités) : il change le titre, le chapô, le texte ou l'axe (le choix « afficher le
   club » reste celui de l'auteur), et ajoute, remplace, retire ou réordonne les photos. Ses changements forment un **brouillon de
   l'équipe** : rien ne part en ligne, l'auteur n'est pas prévenu et la date de modification de son contenu ne
   bouge pas. La fiche montre ce brouillon, marqué comme tel,
   avec un bouton « Abandonner les modifications ».
2. **Republier** (tout contenu retiré) : le contenu revient en ligne, à la même adresse et à sa date de première
   publication. C'est le brouillon de l'équipe s'il existe, sinon la version retirée telle quelle (jamais une révision
   refusée depuis, ni une révision qui attendait au moment du retrait). L'auteur est prévenu : « Ton article « … » est de nouveau en ligne », avec « , avec
   des modifications de l'équipe » s'il y en a. Aucun point n'est crédité de nouveau. Un article de l'équipe (spec 061) se republie sans
   avis, comme à sa publication. L'historique de la fiche indique « Republié ». Le site public ne montre
   aucune mention de l'équipe.
3. **Renvoyer pour correction** (articles, actualités, événements, forums : pas les commentaires ni les messages de
   forum, qui ne se corrigent pas) : avec un motif obligatoire, le contenu passe dans « À corriger ». L'auteur reçoit
   le motif, retrouve son contenu (avec les modifications de l'équipe s'il y en a), le corrige et le soumet de
   nouveau dans la file. Il reste hors ligne d'ici là.

Chaque action est inscrite au journal d'audit. Republier et renvoyer apparaissent aussi dans l'historique de la
fiche ; le brouillon de l'équipe se signale par le bandeau de la fiche.

## Critères d'acceptation

- [ ] Étant donné un article retiré, quand un modérateur le republie, alors il est en ligne à la même adresse, avec
  sa date de première publication, l'auteur est notifié, et le solde de points de l'auteur ne change pas.
- [ ] Étant donné un article retiré, quand un modérateur enregistre un brouillon (titre changé), alors la version en
  ligne n'existe toujours pas, l'auteur n'est pas notifié, et l'aperçu de modération montre le nouveau titre comme
  brouillon de l'équipe.
- [ ] Étant donné ce brouillon, quand le modérateur republie, alors le site public montre le nouveau titre et la
  notification de l'auteur dit que l'équipe a modifié le contenu.
- [ ] Étant donné un article retiré, quand le modérateur ajoute une photo, alors elle va dans le brouillon de
  l'équipe et n'est pas publique ; à la republication, elle est publique.
- [ ] Étant donné un article retiré, quand le modérateur le renvoie pour correction avec un motif, alors il est
  « À corriger », l'auteur reçoit le motif, peut le modifier puis le soumettre, et sa nouvelle version entre dans la
  file « À modérer ».
- [ ] Étant donné un brouillon de l'équipe, quand le modérateur renvoie pour correction, alors l'auteur retrouve le
  texte modifié par l'équipe comme point de départ.
- [ ] Le modérateur peut abandonner son brouillon : le contenu redevient la version retirée.
- [ ] Un commentaire, un message de forum, un événement et un forum retirés se republient ; un commentaire et un
  message de forum ne se renvoient pas pour correction (409).
- [ ] Sans le droit « Modération : approuver », hors de sa DRE, ou sur son propre contenu, les trois actions sont
  refusées (403 ou 404), comme les autres décisions.
- [ ] Le site montre les trois boutons sur un contenu retiré, selon le type et les droits, et le brouillon de
  l'équipe en lieu et place de la version retirée.

## Cas limites et erreurs

- **Contenu qui n'est plus retiré** (déjà republié, repris par l'auteur, en attente) : 409, « recharge la page ».
- **Deux modérateurs en même temps** : le verrou de version refuse le second (409, comme aujourd'hui).
- **L'auteur reprend son contenu retiré** pendant que l'équipe a un brouillon : l'auteur travaille sur sa propre
  dernière version ; le brouillon de l'équipe est abandonné (inscrit au journal d'audit) et le contenu quitte l'onglet « Retirés ».
- **Contenu retiré pendant que l'auteur préparait une nouvelle version** : modifier et republier sont refusés (409,
  « l'auteur retravaille ce contenu ») ; le renvoi pour correction reste possible et porte sur sa version.
- **Compte de l'auteur suspendu, encadrant plus vérifié** : republier est refusé (409), comme une approbation.
- **Forum clos, club à l'arrêt** : les garde-fous de l'approbation s'appliquent (409 avec le message du type) ; le
  renvoi pour correction reste possible. Un événement dont le début est passé se republie, sans invitation ni avis
  de changement (spec 075).
- **Champs invalides** dans le brouillon (titre trop court, axe inconnu) : 422 avec le message habituel.
- **Article de l'équipe** (spec 061) : il se republie déjà depuis « Articles de l'équipe » ; ici, republier est
  aussi possible (par un autre collaborateur que son créateur), modifier non (il se modifie dans son propre
  module).
- **Deux modérateurs en même temps sur le brouillon** : le second est refusé (409). L'auteur qui enregistre son propre
  contenu retiré au même moment peut aussi recevoir ce 409 ; il recharge et ne voit aucun changement.

## Points d'attention

- Une photo ajoutée à un brouillon de l'équipe puis abandonné reste stockée (comme une photo retirée d'un article) :
  rien ne la montre, la purge ne la reprend pas.
- Les garde-fous de l'approbation (forum clos, événement annulé) gardent leurs messages, écrits pour l'approbation.

## Hors périmètre

- Modifier un contenu en ligne ou en attente (seules les photos le sont déjà, spec 067).
- Modifier les commentaires, messages de forum, événements et forums retirés.
- Une mention publique « modifié par l'équipe ».
- Rendre les points d'un contenu : ils restent acquis au retrait et ne sont pas crédités de nouveau.

## Questions ouvertes

Aucune : tranchées le 2026-12-10 (texte et photos des articles et actualités ; l'équipe republie après modification ;
auteur prévenu sans mention publique ; pas de nouveaux points).
