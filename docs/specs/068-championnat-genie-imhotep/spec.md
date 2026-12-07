# 068 — Championnat national Génie Imhotep : inscriptions et résultats

## Objectif

Le Championnat national Génie Imhotep oppose les Clubs Santé du pays dans une compétition de génie en herbe. Jusqu'ici,
les clubs s'inscrivent sur une fiche papier (« Fiche d'inscription, Championnat national Génie Imhotep, 2e édition »),
et le palmarès de la 1re édition est écrit en dur dans le site. Ce module met en ligne :

- **l'inscription officielle** : un encadrant rattaché inscrit son club et ses participants, en reprenant la fiche
  papier ;
- **la gestion des éditions** par l'équipe : ouverture et clôture des inscriptions, validation des clubs ;
- **les résultats** : rencontres et scores des 5 phases, saisis par les DRE puis par l'équipe nationale ;
- **le palmarès public** de chaque nouvelle édition : clubs inscrits, rencontres, champion et joueurs primés, sans
  aucun nom ni contact d'élève ;
- **+200 points** au club champion national (cahier des charges, « Vainqueur d'un défi inter-clubs »).

Utilisateurs : encadrants rattachés à un club, collaborateurs de DRE et de l'équipe nationale, visiteurs du site.

## Comportement attendu

### 1. L'équipe ouvre une édition

Un collaborateur national qui a « Génie Imhotep : créer » crée l'édition (« modifier » pour la changer) : numéro (2e,
3e…), année scolaire, dates d'ouverture et de clôture des inscriptions, date du coup d'envoi. Il peut la modifier tant
qu'aucun club n'est inscrit pour les dates, puis seulement repousser la clôture. Une seule édition est ouverte aux
inscriptions à la fois.

La 1re édition (2025-2026) reste telle qu'elle est aujourd'hui, en données figées : on ne la ressaisit pas.

### 2. L'encadrant inscrit son club

Dans son espace, tant que les inscriptions sont ouvertes, un encadrant rattaché à un club actif ouvre « Championnat
Génie Imhotep » et remplit la fiche, qui reprend la fiche papier :

- **Établissement** : nom, commune et préfecture, repris du club et du référentiel. La commune est saisie si le
  référentiel ne la connaît pas.
- **Chef d'établissement** : nom, prénom, contact (téléphone) et e-mail, saisis.
- **Bloc principal (A)** : 6 titulaires, choisis parmi les élèves membres du club. Nom, prénoms et classe se
  remplissent depuis leur compte. L'encadrant saisit le contact, facultatif.
- **Bloc des remplaçants (B)** : de 0 à 6 élèves, choisis de la même façon.
- **Encadrants** : de 1 à 3, choisis parmi les encadrants rattachés au club, avec le téléphone de leur compte.
- **L'attestation** : « Je certifie l'exactitude des informations et déclare adhérer au règlement officiel du
  Championnat national Génie Imhotep. », cochée.

Il enregistre un brouillon, puis envoie l'inscription. Le site date l'envoi et garde qui l'a envoyée. Tout encadrant
rattaché au club voit et modifie la même inscription : une seule par club et par édition. Jusqu'à la clôture, une
modification d'une inscription envoyée la renvoie en validation.

### 3. L'équipe valide les inscriptions

Un collaborateur qui a « Génie Imhotep : consulter » voit les inscriptions de sa DRE (toutes, au national). Avec
« approuver », il valide une
inscription, ou la renvoie au club avec un motif ; les encadrants du club sont prévenus. Il exporte la liste des
inscriptions de l'édition en CSV, participants compris, sous « Génie Imhotep : exporter ».

### 4. Les résultats, phase par phase

Une édition se joue en 5 phases, dans cet ordre : **préfectorale, communale, inspectorale, régionale, nationale**. La
phase nationale compte des quarts de finale, des demi-finales et une finale.

- Une **rencontre** oppose deux clubs dont l'inscription est validée. Elle porte sa phase, son groupe (par exemple
  « Golfe, zone 1 » ; pour la nationale, le tour), sa date (facultative) et les points de chaque club. Le club qui a
  le plus de points gagne. En cas d'égalité, celui qui saisit désigne le gagnant.
- Le gagnant se qualifie pour la phase suivante. Un club ne joue une rencontre que s'il est qualifié de la phase
  précédente : gagnant d'une rencontre, ou **qualifié sans rencontre** (seul de son groupe, forfait de l'adversaire),
  avec un motif.
- Un collaborateur de DRE qui a « Génie Imhotep : modifier » saisit et corrige les rencontres des 4 premières phases
  entre clubs de sa DRE. La phase nationale est saisie par l'équipe nationale, qui peut aussi tout corriger.
- Quand la finale est saisie, l'édition a son champion : son club reçoit **+200 points**, une seule fois, par le
  journal des points. Si la finale est corrigée et que le gagnant change, les points passent à l'autre club.
- L'équipe nationale clôt l'édition. Une édition close ne change plus.

### 5. Les joueurs primés

L'équipe nationale désigne des joueurs primés parmi les élèves inscrits de l'édition, avec une distinction (« Meilleur
joueur de la finale »…).

### 6. Ce que voit le public

Pour chaque édition créée dans l'admin, les pages Génie Imhotep (palmarès, Hall of Fame) montrent :

- la liste des **clubs inscrits validés** : nom du club, établissement, DRE ;
- les **rencontres** de chaque phase, avec les scores et les qualifiés ;
- le **champion** et les **joueurs primés**, par leur pseudonyme et leur établissement.

Aucun nom ni contact d'élève, d'encadrant ou de chef d'établissement n'est public. Avant le coup d'envoi, la page
d'une édition garde son compte à rebours. La page « Inscription » du championnat renvoie les encadrants vers leur
espace au lieu de son formulaire inactif.

## Critères d'acceptation

- [x] Étant donné une édition ouverte, quand un encadrant rattaché à un club actif envoie une fiche complète (6
      titulaires membres du club, 0 à 6 remplaçants, 1 à 3 encadrants rattachés, chef d'établissement, attestation),
      alors l'inscription est « envoyée », datée, avec son auteur.
- [x] Un second encadrant du même club voit et modifie la même inscription ; il ne peut pas en créer une seconde.
- [x] Nom, prénoms et classe d'un élève viennent de son compte : l'API ignore toute autre valeur envoyée.
- [x] Un élève qui n'est pas membre du club, ou déjà inscrit par un autre club dans la même édition, est refusé
      (422). Un même élève ne peut pas être à la fois titulaire et remplaçant.
- [x] Avant l'ouverture et après la clôture, l'encadrant ne peut ni créer ni modifier (409).
- [x] Un collaborateur de DRE avec « Génie Imhotep : approuver » valide ou renvoie avec motif une inscription de sa DRE ;
      une inscription d'une autre DRE lui répond 404. Les encadrants du club sont prévenus.
- [x] L'export CSV de l'édition liste les inscriptions et leurs participants, sous « Génie Imhotep : exporter », et
      il est journalisé.
- [x] Une rencontre n'accepte que deux clubs différents, validés pour l'édition et qualifiés de la phase précédente ;
      le gagnant est celui qui a le plus de points, ou celui désigné en cas d'égalité.
- [x] Un collaborateur de DRE ne saisit que les 4 premières phases, entre clubs de sa DRE ; la phase nationale lui
      répond 403.
- [x] La saisie de la finale donne +200 points au club champion, une seule fois. Une correction qui change le gagnant
      retire les points du premier et les donne au second, dans le journal des points.
- [x] La page publique d'une édition montre les clubs validés, les rencontres et le champion, et aucune réponse
      publique ne contient de nom, de prénom, de contact ou d'identifiant de compte.
- [x] Un joueur primé paraît par son pseudonyme et son établissement. S'il s'est opposé aux classements publics, ou
      si son compte est effacé, il paraît « Un élève de <établissement> ».
- [x] La 1re édition garde son palmarès actuel, sans changement.
- [x] Chaque création, modification, validation, renvoi, rencontre et clôture est journalisée, sans contact ni nom
      d'élève dans les détails.

## Cas limites et erreurs

- **Club non actif, ou encadrant non rattaché** : la page ne propose pas l'inscription ; l'API répond 404.
- **Moins de 6 élèves membres du club** : l'inscription reste en brouillon, avec le message « Il faut 6 titulaires
  membres du club. »
- **Un élève quitte le club après l'inscription** : il reste sur la fiche, signalé « N'est plus membre du club » à
  l'équipe et à l'encadrant, qui le remplace avant la clôture. Les rencontres ne se saisissent qu'après la clôture
  des inscriptions et le coup d'envoi (409 avant) : jusque-là, la fiche se corrige librement.
- **Un club a déjà joué ou s'est qualifié** : sa fiche ne change plus et l'équipe ne peut plus la renvoyer (409) ;
  pour remplacer un joueur, elle retire d'abord les résultats du club.
- **Un encadrant inscrit se désiste du club** : même signalement.
- **Deux encadrants modifient en même temps** : le second reçoit 409 « L'inscription a changé : recharge la page. »
- **Compte d'un élève inscrit effacé (spec 063)** : la fiche garde « Ancien membre », sans nom ni contact.
- **Inscription renvoyée après la clôture** : l'encadrant peut encore la corriger, seulement pour ce renvoi.
- **Rencontre saisie puis corrigée après des rencontres de la phase suivante** : refus (409) tant que les rencontres
  suivantes qui dépendent du gagnant existent.
- **Plusieurs éditions** : une seule ouverte aux inscriptions ; un élève peut participer à plusieurs éditions.
- **Points du champion** : jamais donnés deux fois, même si la finale est saisie deux fois en même temps.
- **Contact d'un élève** : facultatif ; lu seulement par les encadrants du club et les collaborateurs habilités, jamais
  exporté hors de l'admin ni montré au public.

## Hors périmètre

- La ressaisie de la 1re édition dans la base.
- Les questions du jeu, le chronomètre et l'arbitrage en direct : la compétition se joue hors du site.
- Les autres compétitions de la page Inscription (inter-classes, émission télévisée).
- Un bracket dessiné automatiquement : les rencontres sont listées phase par phase.
- Des points pour les autres phases ou pour les joueurs : seulement +200 au champion.
- Une signature du chef d'établissement : la fiche en ligne est attestée par l'encadrant.

## Questions ouvertes

Tranché le 2026-12-07 par le porteur du projet : élèves choisis parmi les membres du club ; inscriptions et résultats
dans ce module ; tout encadrant rattaché inscrit le club ; le public ne voit que les clubs inscrits (et les résultats) ;
5 phases (préfectorale, communale, inspectorale, régionale, nationale) ; saisie par les DRE puis le national ; +200 au
champion national ; joueurs primés par pseudonyme.

Confirmé le 2026-12-07 : 6 titulaires exactement et de 0 à 6 remplaçants, comme sur la fiche papier ; contact de
l'élève facultatif.
