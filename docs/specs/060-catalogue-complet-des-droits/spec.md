# 060 — Catalogue complet des droits

## Objectif

La grille des droits ne montre que les modules délégables. L'activité, la maintenance et l'administration du
référentiel sont réservées au super-administrateur sans que l'écran le dise. Les collaborateurs et les rôles n'y
figurent pas non plus. Quelques modules en empruntent un autre sans l'indiquer. Le super-administrateur ne peut donc
ni savoir ni régler qui peut faire quoi. Cette spec complète la grille. Elle prolonge les specs 015 et 059 et
l'ADR-0008.

## Comportement attendu

### 1. Trois zones deviennent délégables

| Module | Actions | Ce qu'il ouvre |
|---|---|---|
| **Suivi d'activité** | Consulter, Exporter | la page « Activité » et son export CSV |
| **Maintenance et annonce** | Consulter, Modifier | le mode maintenance et l'annonce « site officiel en ligne » |
| **Référentiel national** | Créer, Modifier | les DRE, les IESG, les axes et les types d'activité |

1. Le lien du menu et la page apparaissent pour qui a le droit de les consulter. Ces trois modules ne s'exercent qu'au
   niveau national : un collaborateur limité à une DRE reçoit 403. Le super-administrateur garde tout.
2. Lire le référentiel et gérer les établissements restent dans « Clubs et DRE », comme aujourd'hui.
3. Pendant une maintenance, celui qui a « Maintenance : modifier », au niveau national et avec la double
   authentification active, continue d'entrer, comme le super-administrateur. Sinon il ne pourrait plus la lever.
4. « Maintenance : modifier » et « Référentiel : créer / modifier » sont sensibles : double authentification exigée.

### 2. Cartes et QR codes devient un vrai module

1. « Cartes : modifier » suspend et réactive une carte. Aujourd'hui, cela passe par « Inscrits : modifier ».
2. Pour que personne ne perde rien, la migration donne « Cartes : modifier » à chaque rôle et à chaque collaborateur
   qui a « Inscrits : modifier ». « Cartes : consulter », qui n'ouvrait rien, sort du catalogue et ses lignes sont
   retirées. « Cartes : modifier » est sensible.

### 3. Ce qui reste réservé est visible

1. Sous la grille, une partie « Réservé au super-administrateur » liste ce qui ne se délègue pas :
   - **Collaborateurs** : inviter, modifier, suspendre, révoquer, double authentification, super-administrateurs ;
   - **Rôles** : créer, modifier, désactiver.
2. Ces lignes ne se cochent pas, et l'API refuse de les donner.

### 4. Les droits empruntés sont dits

Sous le nom du module concerné, une ligne courte l'indique :

- **Clubs et DRE** : donne aussi la lecture du référentiel, les établissements, leurs doublons et leur fusion ;
- **Rapports** : les pièces jointes demandent aussi « Modération : consulter » ;
- **Quiz et certification** : l'export des candidats demande « Inscrits : exporter » ;
- **Points** : donne aussi la page « Gold » des jeux ;
- **Agenda** : annuler un événement de club demande « Dépublier », un événement de l'équipe « Modifier » ;
- **Contenus et rubriques** (à venir) : aucun écran ne s'en sert encore, les décisions passent par « Modération ».

## Critères d'acceptation

- [x] Après la migration, chaque collaborateur garde exactement ses accès. Celui qui avait « Inscrits : modifier »
      suspend toujours une carte.
- [x] Après la migration, aucun rôle ni collaborateur ne reçoit l'activité, la maintenance ou le référentiel.
- [x] Étant donné un collaborateur avec « Suivi d'activité : consulter », il lit l'activité mais reçoit 403 sur
      l'export. Sans ce droit, il reçoit 403 sur les deux, et l'essai est journalisé.
- [x] Avec « Maintenance : consulter », il voit l'état mais ne peut pas le changer (403).
- [x] Avec « Maintenance : modifier », il active la maintenance et continue d'utiliser le site et l'API. Un autre
      collaborateur sans ce droit est bloqué.
- [x] Avec « Référentiel : créer », il crée une DRE, une IESG, un axe et un type d'activité, mais ne les modifie pas.
- [x] Sans « Cartes : modifier », suspendre une carte répond 403, même avec « Inscrits : modifier ».
- [x] Donner un droit de collaborateurs ou de rôles, à un rôle ou à une personne, est refusé (422).
- [x] Un droit sensible de ces nouveaux modules exige la double authentification. Il ne peut pas être ajouté dans les
      24 heures qui suivent un changement d'e-mail, comme les autres.
- [x] Le menu et les pages suivent ces droits. Une page ouverte sans droit renvoie au tableau de bord.
- [x] La grille montre tous les modules, les lignes réservées et les droits empruntés. Elle reste utilisable à 375 px
      et au clavier.

## Cas limites et erreurs

- **Rôle « Administrateur national »** : il ne reçoit pas les nouveaux modules d'office. Le super-administrateur les
  ajoute s'il le veut, avec l'aperçu de la spec 059.
- **Droit retiré pendant une maintenance** : le collaborateur est bloqué dès sa requête suivante.
- **Dernier détenteur** : rien n'empêche de retirer le droit de maintenance à tous ; le super-administrateur le garde.
- **« Cartes : modifier » coché avant la 060 sans « Inscrits : modifier »** : il n'ouvrait rien ; la migration le
  retire, pour que personne ne gagne un accès.
- **Rôle qui n'avait que des droits de cartes** : il recevrait zéro droit ; la migration lui donne, ainsi qu'à ceux
  qui le suivent, « Tableau de bord : consulter ».
- **Ancienne version du site** qui envoie un droit inconnu : refus clair (422), rien ne change.

## Hors périmètre

- Déléguer la gestion des collaborateurs ou des rôles.
- Découper « Clubs et DRE » ou les droits empruntés en nouveaux modules.
- Les modules « à venir » (contenus, récompenses, notifications) : ils restent repliés.

## Questions ouvertes

Aucune. Tranché le 2026-12-02 : activité, maintenance et référentiel délégables ; collaborateurs et rôles réservés et
affichés ; cartes en module propre ; droits empruntés indiqués.
