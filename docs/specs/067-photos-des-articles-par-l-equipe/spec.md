# 067 — Photos des articles gérées par l'équipe

## Objectif

Un article d'élève arrive souvent sans photo, avec une photo floue, ou avec une photo qui ne peut pas être publiée (un
visage reconnaissable, une mauvaise image). Aujourd'hui, l'équipe ne peut que l'approuver tel quel, le renvoyer à
corriger ou le refuser. Avec cette spec, un membre de l'équipe qui a le droit d'approuver peut aussi **ajouter**,
**remplacer** ou **retirer** les photos d'un article, et changer leur **légende**, leur **ordre** et la **couverture**.
Il le fait depuis le centre de modération, pendant la relecture ou sur un article déjà en ligne.

Contenus concernés : tous les articles soumis à la modération, c'est-à-dire les articles personnels (élèves et
encadrants) et les actualités de club (rédigées par le président du club). Les articles de l'équipe nationale ont déjà
leur propre éditeur (spec 061) et ne changent pas.

## Comportement attendu

1. Dans le centre de modération, l'aperçu d'un article affiche ses photos. Pour un collaborateur qui a le droit
   « Modération : approuver » sur cet article (dans sa DRE), le bloc devient modifiable : « Ajouter une photo », et
   pour chaque photo « Remplacer », « Retirer », « Mettre en couverture », la légende et les flèches d'ordre.
2. **Ajouter** : comme pour l'auteur, une photo JPEG, PNG ou WebP de 8 Mo au plus, une légende facultative, et
   l'attestation à cocher (« J'ai l'accord des personnes reconnaissables… »). Elle est attestée par le collaborateur. Un
   article garde 5 photos au plus.
3. **Remplacer** : le collaborateur choisit une nouvelle image et coche l'attestation. La nouvelle photo prend la place
   de l'ancienne : même rang, même rôle de couverture, et même légende sauf s'il en saisit une autre. L'ancienne quitte
   l'article.
4. **Retirer** : la photo quitte l'article. Si c'était la couverture, la suivante prend sa place.
5. **Article en attente de modération** : les changements portent sur la version soumise, celle qui sera publiée si
   l'article est approuvé. La décision (approuver, faire corriger, refuser) se prend ensuite comme d'habitude.
6. **Article en ligne** : chaque changement est publié aussitôt, sans repasser par la file. L'article garde son
   adresse, sa date de publication et ses points : aucun point n'est donné ni retiré. La version précédente reste dans
   l'historique de l'article.
7. **L'auteur est prévenu** par une notification : « L'équipe des Clubs Santé a modifié les photos de ton article
   « Titre ». » Le lien mène à son article. Pour une actualité de club, les mêmes personnes que pour une décision sont
   prévenues. Une série de changements ne crée qu'une notification par personne tant qu'elle n'est pas lue.
8. L'auteur retrouve les nouvelles photos dans son espace. S'il retravaille ensuite son article, il repart de ces
   photos.
9. Chaque action est inscrite au journal d'activité de l'admin, avec le collaborateur, l'article et la photo.

## Critères d'acceptation

- [x] Étant donné un article d'élève en attente, quand un collaborateur qui a « Modération : approuver » ajoute une
      photo attestée, alors la version soumise compte cette photo, et l'approbation publie l'article avec elle.
- [x] Étant donné un article publié, quand le collaborateur ajoute, remplace ou retire une photo, alors la page publique
      de l'article montre aussitôt le changement. L'adresse, la date de publication et le solde de points de l'auteur
      ne changent pas, et l'ancienne version reste dans l'historique.
- [x] Quand une photo est remplacée, la nouvelle garde le rang, la couverture et la légende de l'ancienne (sauf
      nouvelle légende saisie), et l'ancienne n'est plus servie par la page publique de l'article.
- [x] Une actualité de club en attente ou publiée se traite de la même façon. L'article d'un encadrant aussi.
- [x] L'auteur reçoit une notification au premier changement. Les changements suivants n'en créent pas d'autre tant
      qu'elle n'est pas lue.
- [x] Chaque ajout, remplacement, retrait et changement (légende, couverture, ordre) est journalisé avec le
      collaborateur, l'article et la photo ; pour un changement, les champs changés, jamais le texte de la légende.
- [x] L'auteur voit et peut lire (vignette et grande taille) une photo ajoutée par l'équipe dans son espace.
- [x] Un collaborateur sans le droit « Modération : approuver » reçoit un refus (403). Un collaborateur hors de la
      DRE de l'article reçoit un 404, comme pour les décisions. Dans les deux cas, rien ne change.
- [x] Sans attestation, l'ajout et le remplacement sont refusés (422) avec le message de l'auteur.
- [x] Au-delà de 5 photos, l'ajout est refusé (409). Un remplacement reste possible à 5 photos.
- [x] Dans le centre de modération, un collaborateur avec le droit voit les actions sur les photos, et un collaborateur
      qui peut seulement consulter ne les voit pas.

## Cas limites et erreurs

- **L'auteur retravaille son article** (brouillon ouvert depuis la publication, article à corriger, ou retiré de la
  file par son auteur) : refus (409) « L'auteur est en train de modifier cet article : attends qu'il le renvoie. »
- **Article refusé ou dépublié** : refus (409) « Les photos de cet article ne peuvent plus être modifiées. »
- **L'article a changé entre-temps** (décision d'un autre modérateur, auteur qui l'a retiré de la file) : la version
  ne correspond plus, refus (409) avec le message des décisions : « Ce contenu a changé depuis que tu l'as ouvert :
  recharge la page et relis-le. »
- **Image invalide, trop lourde ou dans un format refusé** : mêmes messages que pour l'auteur, et rien ne change.
- **Stockage indisponible** : refus (503) « L'enregistrement des photos est indisponible pour le moment : réessaie
  plus tard. » Aucun fichier orphelin n'est laissé.
- **Photo inconnue ou d'un autre article** : 404.
- **Le contenu n'est pas un article** (commentaire, rapport, partage…) : 404 sur ces routes.
- **Le collaborateur est l'auteur de l'article** : même refus que pour les décisions (403 « Tu ne peux pas décider de
  ton propre contenu. »).
- **Compte de l'auteur suspendu ou en cours d'effacement**, article en ligne : les changements restent possibles,
  pour pouvoir retirer une photo problématique.
- **Retrait de la dernière photo** : l'article n'a plus de photo ni de couverture, et reste valide.
- **Changement sans aucun champ** (seulement la version) : refus (422) « Indique ce qui change : la légende, la
  couverture ou l'ordre. », pour ne pas publier une révision identique ni prévenir l'auteur pour rien.
- **Celui qui approuve sait qui a attesté** : dans l'aperçu, une photo ajoutée par l'équipe est marquée « Ajoutée par
  l'équipe ».
- **Monter ou descendre une photo d'un article en ligne** échange deux rangs en deux requêtes : deux révisions sont
  publiées coup sur coup. Accepté : le texte ne change pas, et l'historique reste juste.
- **Une photo retirée ou remplacée pendant la relecture**, qu'aucune autre version n'utilise, reste sur le disque
  (sans être servie à personne d'autre que l'équipe et l'auteur) : la purge à 90 jours ne vise que les contenus
  refusés. Accepté pour l'instant, avec la trace au journal ; à reprendre avec un balayage des photos sans version.
- **Une photo retirée d'un article en ligne** peut rester dans le cache des navigateurs qui l'ont déjà affichée : les
  photos publiques sont mises en cache un an. L'API ne la sert plus.

## Hors périmètre

- Modifier le texte, le titre ou l'axe d'un article d'élève : l'équipe le fait corriger par l'auteur, comme
  aujourd'hui.
- Les photos des autres contenus : rapports d'activité, partages, fiches.
- Un recadrage ou une retouche d'image dans le site.
- Une banque de photos de l'équipe à réutiliser d'un article à l'autre.
- Un droit dédié dans la grille des rôles : on reprend « Modération : approuver ».

## Questions ouvertes

Aucune. Tranché le 2026-12-07 : en modération et en ligne ; tous les articles soumis (articles personnels et
actualités de club) ; l'auteur est prévenu par notification ; le droit est « Modération : approuver ».
