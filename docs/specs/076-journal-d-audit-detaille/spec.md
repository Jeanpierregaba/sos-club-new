# 076 — Journal d'audit détaillé : contexte, filtres complets et fiche d'une entrée

## Objectif

L'équipe nationale relit le journal d'audit (spec 015) pour comprendre ce qui s'est passé dans un établissement,
une IESG ou pour une personne. Aujourd'hui, une ligne ne dit que la date, l'action, l'auteur et des détails bruts
(identifiants techniques, clés en anglais). Elle ne se filtre que par action, par auteur et par dates. Sur 12 000
entrées en un mois et demi, il est difficile de retrouver une opération.

La fonctionnalité donne à chaque entrée son contexte lisible, permet de la retrouver par tous les critères utiles et
d'en ouvrir le détail d'un clic.

## Comportement attendu

### La liste

Chaque ligne montre :

- la date et l'heure ;
- l'action, en clair ;
- l'auteur, avec son profil (élève, encadrant, collaborateur, visiteur) ;
- la personne ou l'objet concerné, en clair : le prénom et le nom d'un élève ou d'un encadrant, le nom d'un club,
  d'un établissement, le titre d'un contenu ;
- l'établissement concerné, avec son IESG et sa DRE, quand l'entrée en a un.

### Les filtres

Au-dessus de la liste, une barre de recherche et des filtres qui se combinent :

- **Recherche** : un mot ou un nom. Elle cherche dans le nom et l'identifiant de l'auteur et de la personne
  concernée, dans le pseudonyme d'un élève, le nom du club, de l'établissement, le titre d'un contenu et les
  détails de l'entrée.
- **Action**, comme aujourd'hui, et **catégorie d'actions** (comptes, clubs et adhésions, modération, référentiel,
  points et jeux, Génie Imhotep, administration, données personnelles).
- **Profil de l'auteur** : élève, encadrant, collaborateur, visiteur, ou « sans auteur » (opérations automatiques).
- **Profil de la personne concernée** : élève, encadrant, collaborateur, visiteur.
- **DRE**, puis **IESG** (la liste se limite à la DRE choisie), puis **établissement** (recherche par nom, limitée
  à l'IESG ou à la DRE choisie).
- **Dates** : du… au…, comme aujourd'hui.

Les filtres actifs s'affichent en pastilles, chacune avec sa croix, plus un bouton « Tout effacer ». Ils sont dans
l'adresse de la page : on peut la recharger ou la partager sans les perdre. Le nombre d'opérations trouvées
s'affiche au-dessus de la liste.

### La fiche d'une entrée

Un clic sur une ligne (ou Entrée au clavier) ouvre un panneau latéral avec :

- la date et l'heure exactes, l'action et sa catégorie ;
- l'auteur : nom, identifiant, profil, avec un lien « Toutes ses opérations » ;
- la personne ou l'objet concerné : libellé, type, avec un lien « Toutes les opérations le concernant » et, s'il
  existe, un lien vers sa page de l'espace admin (fiche d'un inscrit ou d'un collaborateur, article, forum, quiz,
  document de la bibliothèque, édition du Génie Imhotep) ;
- l'établissement, l'IESG et la DRE ;
- les détails de l'entrée, en clair : un libellé français par clé connue, les valeurs « avant / après » côte à côte,
  les identifiants techniques remplacés par le libellé quand il est connu ;
- l'adresse réseau enregistrée, **pour un super-administrateur seulement** ;
- l'identifiant technique de l'entrée, pour le citer.

Le panneau se ferme par la croix, Échap ou un clic à côté. Son adresse (`?entree=…`) se partage.

## Critères d'acceptation

- [ ] Étant donné une adhésion validée par un encadrant, quand on lit le journal, alors la ligne montre l'élève
      concerné, son établissement, l'IESG et la DRE, et le profil « encadrant » de l'auteur.
- [ ] Étant donné des entrées dans deux établissements, quand on filtre par l'un, alors seules ses entrées restent,
      quel que soit le type de l'entrée (compte, adhésion, club, contenu, établissement, Génie Imhotep).
- [ ] Filtrer par IESG ou par DRE garde les entrées de tous ses établissements ; une entrée sans établissement mais
      avec une DRE (`perimetre`) reste visible au filtre DRE.
- [ ] Filtrer par profil d'auteur « élève » ne garde que les actions d'élèves ; « sans auteur » ne garde que les
      opérations automatiques.
- [ ] Filtrer par profil de la personne concernée « encadrant » garde, par exemple, l'activation d'un encadrant par
      un collaborateur.
- [ ] La recherche trouve une entrée par le nom, l'identifiant ou le pseudonyme de l'auteur ou de la personne
      concernée, par le nom d'un club ou d'un établissement ; elle ignore les majuscules et les accents.
- [ ] Les filtres se combinent (ET) ; le total et la pagination suivent les filtres.
- [ ] Un clic sur une ligne ouvre sa fiche avec les informations ci-dessus ; `?entree=<id>` rouvre la même fiche.
- [ ] L'adresse réseau ne figure dans la réponse de l'API que pour un super-administrateur.
- [ ] Les droits ne changent pas : seul un collaborateur au droit « journal / consulter », de périmètre national,
      lit le journal et ses fiches (403 sinon).
- [ ] Le journal reste en ajout seul : rien de la fonctionnalité ne modifie ni ne supprime une entrée.

## Cas limites et erreurs

- **Entrée sans cible** (connexion, paramètres du site) : pas de « concerné » ni d'établissement, la ligne reste
  lisible.
- **Cible supprimée ou compte effacé** (spec 063) : la ligne garde l'action et l'auteur enregistrés ; le concerné
  s'affiche « Compte effacé » ou « Introuvable », sans erreur.
- **Établissement fusionné** (spec 042) : l'entrée se rattache à l'établissement qui l'a absorbé, celui où vit
  aujourd'hui la personne ou le club ; le filtre le trouve sous ce nom.
- **Personne qui a changé d'établissement** : l'établissement affiché est celui d'aujourd'hui (voir le plan). Les
  détails de l'entrée gardent les valeurs « avant / après » enregistrées au moment de l'action.
- **Entrée inconnue** dans `?entree=` : la fiche dit « Cette opération n'existe pas » ; la liste reste affichée.
- **Recherche trop courte** (moins de 2 caractères) ou trop longue (plus de 100) : refusée avec un message.
- **Filtres incohérents** (une IESG d'une autre DRE) : aucun résultat, sans erreur.
- **Type d'entrée nouveau**, sans règle de rattachement : il s'affiche avec son type et son identifiant, sans
  établissement ; un test liste les types connus pour qu'on n'en oublie pas.

## Hors périmètre

- Journaliser de nouvelles activités (connexions de tous, quiz joués, pages consultées) : on enrichit l'existant.
- Exporter le journal filtré.
- Modifier, annoter ou supprimer une entrée.
- Ouvrir le journal aux collaborateurs de périmètre DRE.

## Questions ouvertes

Aucune. Tranché le 2026-12-18 :

- enrichir les lignes existantes, sans nouvelles activités journalisées ;
- profil de l'auteur et de la personne concernée, en deux filtres ;
- adresse réseau visible par un super-administrateur seulement.
