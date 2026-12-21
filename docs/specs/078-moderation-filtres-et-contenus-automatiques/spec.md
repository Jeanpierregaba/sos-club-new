# 078 — Modération : filtres complets, tri et contenus automatiques

## Objectif

La file de modération (spec 023) mélange les contenus à relire et ceux qui n'ont pas à l'être. Les commentaires
paraissent d'office (ADR-0018) ; les partages, eux, attendent encore la vérification d'un modérateur (spec 044). La
pastille du menu compte tout. La liste va du plus ancien au plus récent et ses filtres sont limités.

La fonctionnalité réserve « À modérer » et sa pastille aux contenus qui demandent une décision, rend les partages
automatiques, et permet de retrouver un contenu par tous les critères utiles.

Décision du porteur du projet (2026-12-21) : un partage déclaré est **validé d'office**, avec ses points. Elle
remplace la décision Q23 (vérification par un modérateur avant les points).

## Comportement attendu

### A. Commentaires et partages : silencieux

1. La pastille de « Modération » dans le menu, l'annonce de l'accueil admin et l'indicateur « Contenus en attente de
   validation » ne comptent plus ni les commentaires ni les partages.
2. L'onglet « À modérer » ne les montre plus. L'onglet « Publiés » non plus.
3. Un onglet **« Commentaires et partages »** les réunit, sans pastille. L'équipe les y relit quand elle le souhaite et
   retire ceux qui posent problème, avec un motif.
4. Les messages des forums publics ne changent pas : ils sont relus avant de paraître, donc comptés.

### B. Partages validés d'office

1. L'élève ou l'encadrant colle le lien de sa publication. Les contrôles actuels restent : lien `https` du bon réseau,
   lien jamais déclaré, une fois par réseau (son article) ou par article (republication), 3 déclarations par jour.
2. Si tout est bon, le partage est validé aussitôt et les points sont crédités (+50 ou +10 au barème en vigueur, avec
   la part du club). La page le lui dit.
3. L'équipe peut **retirer** un faux partage, avec un motif. Ses points sont annulés au registre, la part du club
   aussi, et l'auteur est prévenu. « Mes partages » affiche « Retiré » et le motif.
4. Après un retrait, le réseau et le lien se libèrent : la personne peut déclarer un bon lien et gagner ses points.

### C. Filtres

Au-dessus de la liste, comme dans le journal d'audit (spec 076), des critères qui se combinent :

- **Recherche** : titre ou texte du contenu, nom, identifiant ou pseudonyme de l'auteur, club, établissement, article
  commenté ou partagé. Sans tenir compte des majuscules ni des accents.
- **Type** de contenu, limité aux types de l'onglet, et **axe**.
- **Profil de l'auteur** : élève, encadrant, équipe, visiteur.
- **DRE**, puis **IESG**, puis **établissement**.
- **Club**, par son nom : celui du contenu, sinon celui de son auteur.
- **Version** : première publication, ou nouvelle version d'un contenu en ligne.
- **Photos** : avec, ou sans. Axe, version et photos ne concernent pas les commentaires et les partages.
- **Dates** de soumission : du… au…
- **Tri** : du plus récent au plus ancien (par défaut), ou l'inverse.

Les filtres actifs s'affichent en pastilles, avec une croix chacune et « Tout effacer ». Ils sont dans l'adresse de
la page et se gardent d'un onglet à l'autre. Le nombre de contenus trouvés s'affiche. La liste se lit par pages de 50.

## Critères d'acceptation

- [x] Étant donné un article, un commentaire et un partage en attente, alors la pastille, l'accueil admin et
      l'indicateur comptent 1, et « À modérer » ne montre que l'article.
- [x] Un message de forum public en attente est compté et montré dans « À modérer ».
- [x] « Commentaires et partages » montre les commentaires et les partages, en ligne ou encore en attente, et rien
      d'autre ; « Publiés » n'en montre aucun.
- [x] Étant donné une déclaration de partage valide, alors elle est « Validée » dans la réponse et les points sont au
      registre, une seule fois, avec la part du club.
- [x] Deux déclarations simultanées du même lien ou du même réseau ne créditent qu'une fois.
- [x] Étant donné un partage validé, quand un modérateur le retire avec un motif, alors le total de l'auteur et du club
      redescend d'autant, l'auteur est notifié et « Mes partages » montre « Retiré » et le motif.
- [x] Un second retrait du même partage est refusé et n'annule rien de plus.
- [x] Après un retrait, une nouvelle déclaration pour le même réseau est acceptée et crédite les points.
- [x] Sans « Modération : dépublier » et « Partages : approuver », un collaborateur ne retire pas un partage (403) ; un
      collaborateur d'une autre DRE ne le voit pas (404).
- [x] La file va du plus récent au plus ancien par défaut ; `ordre=ancien` l'inverse.
- [x] Chaque filtre ne garde que ses contenus ; ils se combinent (ET) ; le total et les pages les suivent.
- [x] La recherche « epidemie » trouve « Épidémie ». Un `%` saisi est cherché tel quel.
- [x] Un collaborateur de DRE ne voit que sa DRE, quels que soient les filtres envoyés.
- [x] À 375 px, les filtres se replient sous un bouton et rien ne déborde.

## Cas limites et erreurs

- **Commentaires ou partages déjà en attente au déploiement** : ils restent dans « Commentaires et partages », avec
  l'état « En attente », en tête de liste. L'équipe les approuve ou les refuse comme avant. Ils ne bloquent plus de
  nouvelle déclaration.
- **Article retiré du site** : ses partages gardent leurs points, comme aujourd'hui.
- **Points gelés** (fiche incomplète, spec 053) : le partage est validé sans points, et son retrait n'annule rien.
- **Points déjà annulés au registre** : le retrait du partage n'annule pas une seconde fois.
- **Partage retiré** : il ne se republie pas (ses points sont annulés) ; la personne en déclare un nouveau.
- **Filtre invalide dans l'adresse** : ignoré par la page ; l'API répond 422.
- **Page au-delà de la dernière** : liste vide, avec un retour à la première page.

## Risque accepté

Un faux lien rapporte des points tant que personne ne le retire : le site n'ouvre jamais le lien. Trois déclarations
par jour bornent l'abus.

## Hors périmètre

- Décisions groupées (approuver plusieurs contenus à la fois).
- Vérification automatique du lien auprès des réseaux sociaux.
- Signalement d'un commentaire par les lecteurs.
- Libellés du barème enregistrés en base (« … vérifié »).

## Questions ouvertes

Aucune.
