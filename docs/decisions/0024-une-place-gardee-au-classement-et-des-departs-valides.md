# 0024 — Une place gardée au classement, et des départs validés

- **Statut** : Accepté (spec 079). Amende les ADR-0008, 0013, 0016 et 0023
- **Date** : 2026-12-21

## Contexte

Le classement est calculé à chaque lecture à partir des conditions du moment (ADR-0013, ADR-0016). Une affiliation
retirée, un compte suspendu ou supprimé, une fiche en retard, un club passé hors service, ou la case d'opposition
faisaient donc disparaître quelqu'un sans que personne ne l'ait décidé. Le porteur du projet demande que rien ne fasse
sortir quelqu'un du classement, ni baisser ses points, sans la validation d'un super-administrateur, et que les
suppressions de compte et les retraits d'affiliation soient validés avant de prendre effet.

## Options envisagées

1. **Publier le classement par photos validées** : rien ne bouge sans décision, mais les gains ne se voient plus en
   direct.
2. **Bloquer chaque action séparément** : il suffit d'oublier une cause, présente ou future, pour percer la règle. Les
   causes liées au temps (fiche en retard, délai d'un club échu) n'ont d'ailleurs aucune action à bloquer.
3. **Garder une place par personne et par club classé** : le classement montre qui remplit les conditions, ou qui a une
   place non libérée. La garantie ne dépend plus de la cause.

## Décision

Option 3, le 2026-12-21.

- `place_classement` garde la place, le club et la DRE. Elle n'est jamais une source de points : un score reste une
  somme du registre (ADR-0004).
- Une vérification compare les places et les conditions : elle crée les places manquantes, ouvre une « sortie à
  valider » avec sa cause, et la ferme si la cause disparaît. Les actions connues l'appellent dans leur transaction,
  avant et après le changement ; l'API la lance aussi toutes les 15 minutes, pour les causes liées au temps.
- Seul un super-administrateur libère une place, la maintient, masque quelqu'un, ou valide une baisse de points. Ces
  gestes, comme toutes les écritures sur les points, rejoignent les droits réservés de l'ADR-0008.
- Une suppression de compte, un retrait d'affiliation et un changement d'établissement d'élève deviennent des demandes
  (`demande_validation`). Les droits « Suppressions de compte » et « Retraits d'affiliation » se délèguent, avec la
  double authentification.
- La case d'opposition de la spec 063 disparaît : l'opposition se demande par écrit, et un super-administrateur masque
  la personne.

## Conséquences

- Un compte suspendu, ou un club hors service, reste affiché tant que sa sortie n'est pas validée.
- Retirer un partage (ADR-0023), révoquer un certificat ou corriger une finale ne baisse les points qu'après
  validation, sauf si l'auteur du geste est super-administrateur.
- L'effacement d'un compte n'attend pas : la place reste, signée « Ancien membre », sans club.
- La vérification vit dans l'API et non dans la crontab du VPS : rien à installer, mais elle s'arrête avec l'API.
  L'écran montre la date de la dernière et alerte au-delà d'une heure.
- À confirmer par le juriste avant la production : le réaffichage d'office de ceux qui avaient coché la case, et le délai
  légal pour répondre à une demande d'effacement (loi n° 2019-014).
