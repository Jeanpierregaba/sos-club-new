# 056 — Rapports d'activité par axe

Sources : demande du 2026-12-01 ; [spec 038](../038-rapports-d-activite/spec.md) (rapports), complétée ici et non
remplacée ; ADR-0004, ADR-0009.

Décisions du porteur du projet (2026-12-01) :

- l'encadreur **choisit d'abord l'axe**, y dépose ses rapports et retrouve ceux déjà déposés pour cet axe ;
- seul le **rapport d'activité** est concerné : le mensuel et le bilan restent globaux au club ;
- un rapport, **un seul axe** ;
- le **barème ne change pas**.

## Objectif

L'axe existe déjà dans le rapport d'activité, mais c'est une liste parmi d'autres champs. L'encadreur (et le
président, qui dépose les mêmes rapports) doit voir ce que son club a fait dans chacun des 7 axes et déposer
directement au bon endroit. L'équipe nationale doit retrouver les rapports d'un axe.

## Comportement attendu

### 1. Page « Rapports » de l'encadreur et du président

1. Une section **Rapports d'activité par axe** montre une carte par axe actif, dans l'ordre du référentiel : nom de
   l'axe, nombre de rapports du club soumis (en examen ou à corriger) et nombre de rapports approuvés. Un axe sans
   rapport l'indique (« Aucun rapport »).
2. Les compteurs couvrent **l'année académique en cours** (spec 034), d'après la date de l'activité, sur tous les auteurs du club.
   Les brouillons, les refusés et les doublons ne comptent pas.
3. Le **rapport mensuel** et le **bilan semestriel** gardent leurs boutons, à part, pour l'encadreur seulement. Le
   bouton « Rapport d'activité » sans axe disparaît : le dépôt passe par un axe.
4. Les onglets « Mes rapports » et « Rapports du club » restent, avec le nom de l'axe sur chaque rapport d'activité.

### 2. Page d'un axe

1. Elle montre le nom et la description de l'axe, un bouton **Nouveau rapport pour cet axe**, puis les rapports
   d'activité de cet axe que la personne a le droit de voir, toutes années confondues : les siens, brouillons
   compris, et ceux du club déjà soumis.
2. Le nouveau rapport s'ouvre avec **l'axe déjà rempli**.

### 3. Formulaire

1. L'axe est affiché en tête du formulaire. L'auteur peut encore en **changer** tant que le rapport est modifiable
   (brouillon ou à corriger) : une erreur de choix ne l'oblige pas à tout ressaisir.
2. L'axe reste obligatoire pour soumettre. Tout le reste (champs, justificatifs, soumission, points) est inchangé.
3. La page d'un rapport soumis et son PDF affichent son axe.

### 4. Équipe nationale

1. L'archive **Administration > Rapports** se filtre par axe, affiche l'axe, et l'export CSV gagne une colonne
   « Axe » en dernière position. La file de modération filtre déjà par axe.

### 5. Rapports existants

Ils sont classés d'après l'axe qu'ils portent déjà. Aucun n'est modifié ni à ressaisir. Un ancien brouillon sans axe
reste dans « Mes rapports » et son auteur y choisit l'axe.

## Critères d'acceptation

- [x] Étant donné un encadreur d'un club en service, quand il ouvre « Rapports », alors il voit une carte par axe
      actif, dans l'ordre, avec les nombres de rapports soumis et approuvés du club pour l'année
      académique.
- [x] Les compteurs ignorent brouillons, refusés, doublons, rapports d'un autre club et d'une autre année.
- [x] Étant donné un axe, quand l'auteur crée un rapport depuis sa page, alors le brouillon porte cet axe, et les
      mêmes droits qu'aujourd'hui s'appliquent (encadreur vérifié ou président, club en service).
- [x] Créer un rapport d'activité avec un axe inconnu ou inactif, ou un mensuel ou un bilan avec un axe, est refusé
      (422) et ne crée aucun brouillon.
- [x] La page d'un axe ne montre que les rapports de cet axe que la personne peut déjà voir ; le brouillon d'un autre
      n'y apparaît jamais.
- [x] Quand l'auteur change l'axe d'un rapport modifiable, alors le rapport change de page ; un rapport soumis,
      approuvé ou refusé ne change pas d'axe.
- [x] Le président dépose par axe et ne voit ni mensuel ni bilan.
- [x] L'axe s'affiche sur le rapport lu, dans les listes et dans le PDF.
- [x] L'archive de l'équipe se filtre par axe et son CSV contient l'axe, dans le périmètre du collaborateur.
- [x] Les points crédités à l'approbation sont identiques à ceux d'avant (activité, mensuel, bilan, doublon).
- [x] Les écrans tiennent à 375 px sans débordement et s'utilisent au clavier.

## Cas limites et erreurs

- **Axe désactivé** : plus de carte ni de nouveau dépôt, sauf s'il a déjà des rapports visibles : la carte reste,
  marquée « Axe fermé », sans bouton de dépôt. Un brouillon qui le porte déjà peut encore être soumis (règle 038).
- **Axe inconnu dans l'adresse** : page « introuvable », avec un retour à « Rapports ».
- **Rapport à corriger** : pour le club, l'axe affiché et compté est celui de la dernière version soumise ; l'axe
  changé par l'auteur ne vaut pour les autres qu'à la nouvelle soumission.
- **Entre deux années** (août) ou sans année ouverte : les compteurs couvrent la dernière année académique commencée ;
  sans aucune, ils sont à 0.
- **Club plus en service ou quitté** : les rapports de l'auteur restent lisibles par axe, sans bouton de dépôt.
- **Ni club ni rapport** : le message d'explication actuel, sans cartes.
- **Double clic sur « Nouveau rapport »** : le bouton se bloque pendant l'envoi ; un seul brouillon.
- **Service indisponible** : le message d'erreur habituel, sans perte des brouillons.

## Hors périmètre

- Un axe pour le mensuel et le bilan ; plusieurs axes par rapport ; des champs propres à un axe.
- Des points, un bonus ou un objectif par axe.
- Le suivi national par axe (statistiques, clubs en retard) et tout affichage public.

## Questions ouvertes

Aucune.
