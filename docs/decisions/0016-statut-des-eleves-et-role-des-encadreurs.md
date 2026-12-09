# 0016 — Statut des élèves calculé à la lecture, clubs gérés par leurs encadreurs

- **Statut** : Accepté
- **Date** : 2026-11-30

## Contexte

La spec 053 réserve la certification, les points et le classement officiel aux membres des clubs, restreint le compte
d'un élève dont la fiche d'adhésion reste incomplète, et confie la vie du club à ses encadreurs.

## Options envisagées

1. **Statut stocké**, mis à jour par chaque événement et par une commande quotidienne.
2. **Statut calculé à chaque lecture**, à partir de la fiche, de sa date limite et de l'adhésion.

## Décision

Option 2. `app/eleves/statut.py` écrit les conditions une seule fois, en SQL : elles servent à une personne comme à un
classement entier. La date limite de la fiche (`eleve.fiche_avant_le`) est posée par la base, à l'inscription.

Les encadreurs actifs d'un club décident des adhésions, de la présidence (effet immédiat) et du bureau. L'équipe n'agit
à leur place que dans un club sans encadreur actif. Le circuit proposition, confirmation, validation des passations
disparaît ; la table `club_passation` reste comme historique des présidences.

## Conséquences

- Amende les ADR-0003 et 0008 (passations validées par l'équipe), 0011 (confirmation par l'équipe) et 0013 (élèves
  classés).
- Aucune tâche planifiée : la restriction tombe et se lève d'elle-même.
- Tout nouvel accès au jeu ou aux points d'un élève passe par `statut.py`.
- La bienvenue (+100) est le seul gain versé avant l'adhésion.

## Amendement du 2026-12-09 : bureau à 21 postes (spec 072)

Le bureau compte le président et 20 postes : vice-président, secrétaire général et son adjoint, trésorier général et
son adjoint, un coordonnateur et un adjoint pour chacun des 7 axes, un conseiller. Les postes « communication » et
« organisation » sont retirés ; leurs titulaires sont prévenus, l'historique les garde. L'intitulé s'accorde au sexe de
l'élève, lu sur sa fiche d'adhésion. L'API ne transmet jamais le champ, mais l'intitulé accordé laisse deviner le sexe
d'un élève du bureau à tout le cercle du club : choix assumé du porteur du projet (2026-12-09), noté dans
`docs/SECURITY.md` et à déclarer à l'IPDCP. Ordre, groupes et intitulés vivent dans `app/clubs/postes.py`.
