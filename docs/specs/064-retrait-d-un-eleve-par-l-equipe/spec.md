# 064 — Retrait d'un élève d'un club par l'équipe

## Objectif

Aujourd'hui seul un encadreur du club retire un élève confirmé (spec 033). Un club sans encadreur actif, ou un
signalement reçu par l'équipe (élève parti, inscrit au mauvais club, doublon), reste sans solution. L'équipe doit
pouvoir retirer un élève depuis le suivi des clubs, comme elle peut déjà y désigner un président (spec 053). Suite
prévue par la spec 033 (TASKS.md).

## Comportement attendu

**Retirer un élève (collaborateur avec « Clubs et DRE : Approuver »)**
1. Dans « Suivi des clubs », j'ouvre la fiche d'un club de mon périmètre, puis « Membres ».
2. Sous chaque élève confirmé, « Retirer du club » demande un motif (10 caractères au moins).
3. Je confirme : l'élève quitte le club. Son poste au bureau est libéré. Le club est recalculé (effectifs,
   activation, échéance éventuelle) et la fiche se met à jour.
4. L'élève est prévenu sur le site, avec le motif ; il peut demander une nouvelle affiliation.
5. L'action est journalisée (« par l'équipe », motif, poste libéré).

## Critères d'acceptation

- [ ] Étant donné un collaborateur national avec « Clubs : Approuver », quand il retire un élève confirmé avec un
      motif suffisant, alors l'affiliation passe à « retirée » (date, auteur, motif), le poste éventuel est libéré,
      le club est recalculé, l'élève reçoit une notification avec le motif et une ligne `adhesion_retiree`
      (`par: equipe`) est écrite au journal.
- [ ] Un collaborateur de DRE retire un élève d'un club de sa DRE ; hors de sa DRE : 404.
- [ ] Sans le droit : 403. Motif trop court : 422. Affiliation qui n'est pas confirmée, ou d'un autre club : 404.
      Version périmée (déjà retirée entre-temps) : 409.
- [ ] Le président ne se retire pas : 409 avec le message actuel (« désigne d'abord un autre président »).
- [ ] Un club qui passe sous le seuil après le retrait reçoit son échéance comme lors d'un retrait par un encadreur.
- [ ] Le bouton « Retirer du club » n'apparaît qu'avec le droit, et seulement pour les élèves confirmés hors
      président.

## Cas limites et erreurs

- Deux collaborateurs retirent le même élève en même temps : le second reçoit 409, la liste se recharge.
- Élève suspendu ou en délai d'effacement (spec 063) : retrait permis, même effet.
- Encadreurs : hors périmètre (le désistement suit déjà son circuit de signalement, spec 033).

## Hors périmètre

- Retirer un encadreur (circuit du désistement, inchangé).
- Déplacer un élève vers un autre club : il refait sa demande d'affiliation.
- Retrait en lot.

## Questions ouvertes

Aucune.
