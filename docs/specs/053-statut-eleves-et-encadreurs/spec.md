# 053 — Statut des comptes élèves, rôle des encadreurs et bureau du club

> Validée le 2026-11-30, points A, B et C compris. Demande du porteur du projet du 2026-11-30.
> Amende Q12, Q17, Q18 et Q19 du PRD, les ADR-0003, 0011 et 0013, et la spec 033.

## Objectif

- Amener chaque élève à compléter sa fiche d'adhésion, sous peine de restriction de son compte.
- Confier aux encadreurs l'adhésion des élèves, la présidence et le bureau de leur club.
- Réserver le jeu complet, la certification et le classement officiel aux vrais membres des clubs.

## Comportement attendu

### Les situations d'un élève

| Situation                       | Quiz des jeux              | Certification | Gagne des points   | Classement officiel |
| ------------------------------- | -------------------------- | ------------- | ------------------ | ------------------- |
| Membre, club actif              | oui (3 vies par jour)      | oui           | oui                | oui                 |
| Membre, club en constitution    | oui (3 vies par jour)      | oui           | oui                | non                 |
| Non membre                      | 3 quiz différents au total | non           | non (question A)   | non                 |
| Fiche incomplète après le délai | non                        | non           | non : points gelés | non                 |

« Membre » : adhésion validée par un encadreur du club (ou par l'équipe, en secours). La restriction pour fiche
incomplète l'emporte sur toutes les autres lignes. Une suspension par l'équipe reste une décision à part.

### 1. Fiche à compléter sous 15 jours

- La fiche est complète quand ses champs obligatoires actuels sont remplis (`complete_le`).
- Le délai finit 15 jours après l'inscription, et au plus tôt 15 jours après la mise en ligne de cette spec : les
  comptes existants ont le temps d'être prévenus. L'inscription exige déjà la fiche : la règle vise en pratique
  les anciens comptes.
- Avant l'échéance, « Mon espace » affiche le nombre de jours restants et un lien vers la fiche.
- Après l'échéance, le compte est restreint. L'élève se connecte toujours, lit son espace et complète sa fiche.
- Points gelés : le solde est conservé tel quel et aucun gain n'est écrit. Rien n'est effacé.
- Dès que la fiche est complète, la restriction tombe aussitôt. Les gains manqués ne sont pas rattrapés.

### 2. Adhésion, présidence et bureau

- Les encadreurs actifs du club valident, refusent (avec motif) ou retirent les adhésions.
- L'équipe ne valide ou ne refuse une adhésion que si le club n'a aucun encadreur actif.
- Un encadreur désigne ou remplace directement le président, parmi les membres. L'effet est immédiat : ni
  proposition du président, ni validation de l'équipe. L'ancien président redevient simple membre.
- L'équipe ne désigne le président que si le club n'a aucun encadreur actif.
- Un encadreur attribue et retire les postes du bureau : vice-président, secrétaire, secrétaire adjoint, trésorier,
  trésorier adjoint, chargé de communication, chargé de l'organisation. Avec le président, huit postes.
- Un élève par poste, un poste par élève. Les postes sont visibles dans « Mon club » par les seules personnes qui
  voient déjà la liste des membres, sous le pseudonyme. Ils ne donnent aucun droit, sauf la présidence (inchangée).
- Chaque décision est journalisée, et l'historique des postes est conservé.

### 3. Élève non membre

- Il peut jouer 3 quiz différents au total. Les quiz déjà joués comptent, dès la mise en ligne. Rejouer un quiz déjà
  commencé reste possible, dans la limite des vies.
- À la limite, un message l'invite à faire valider son adhésion par un encadreur de son club.
- Pas de certification : ni quiz, ni badge, ni nouveau certificat. Ceux déjà obtenus restent.
- Dès la validation de son adhésion, tout s'ouvre. Les comptes visiteurs et les joueurs sans compte ne changent pas.

### 4. Classement officiel

- Les classements publics (DRE, national, semestre, historique) et la carte « Partager mon classement » ne gardent
  que les élèves membres d'un club actif, au compte non restreint. Un club en régularisation, dans son délai,
  compte comme actif. Le gel d'un semestre suit la même règle ; les palmarès déjà gelés ou publiés ne changent pas.

## Critères d'acceptation

### Fiche

- [x] Étant donné un compte existant sans fiche, quand moins de 15 jours ont passé depuis la mise en ligne, alors
      rien n'est restreint et son espace affiche les jours restants.
- [x] Étant donné le délai dépassé sans fiche, alors lancer, reprendre ou répondre à un quiz, au défi du jour ou à la
      certification est refusé (403) avec un message clair.
- [x] Étant donné un élève restreint, quand un contenu de lui est approuvé, alors aucun point n'est écrit, ni pour lui
      ni pour son club, et son solde ne change pas.
- [x] Étant donné un élève restreint, alors il n'est dans aucun classement public ni dans le rang des autres.
- [x] Étant donné un élève restreint, quand il complète sa fiche, alors jeux et classement reviennent aussitôt, avec
      le même solde.

### Adhésion, présidence, bureau

- [x] Un encadreur actif du club valide, refuse ou retire une adhésion ; un encadreur d'un autre club reçoit 404.
- [x] L'équipe qui décide d'une adhésion dans un club ayant un encadreur actif est refusée (409). Sans encadreur
      actif, sa décision passe, dans son périmètre.
- [x] Le président ne peut plus proposer de passation.
- [x] Un encadreur désigne un membre : il devient président aussitôt, l'ancien perd la gestion, les contenus du club
      sont transmis et les deux élèves sont notifiés.
- [x] Désigner un non-membre, un compte suspendu ou un élève restreint est refusé.
- [x] Un encadreur attribue un poste, le remplace et le retire ; deux élèves n'ont jamais le même poste, un élève n'a
      jamais deux postes, même lors de deux demandes simultanées.
- [x] Un membre qui quitte le club perd son poste ; l'historique reste.
- [x] Aucun poste n'apparaît sur une page publique.

### Non membre et classement

- [x] Un élève non membre lance 3 quiz différents ; le 4ᵉ est refusé (403), même lors de deux lancements simultanés.
- [x] Un élève non membre qui avait déjà joué 3 quiz ou plus ne peut pas en lancer un nouveau.
- [x] Un élève dont l'adhésion est à confirmer, refusée ou retirée est non membre.
- [x] Un élève non membre est refusé sur toute la certification, reprise d'une partie comprise.
- [x] Quand son adhésion est validée, il joue sans limite de quiz et accède à la certification.
- [x] Un membre d'un club en constitution joue et gagne des points, mais n'est pas au classement public.
- [x] Quand son club devient actif, il entre au classement avec tous ses points.
- [x] Un visiteur confirmé, un joueur sans compte et un encadreur gardent leurs règles actuelles.

## Cas limites et erreurs

- **Partie en cours quand la restriction tombe, ou quand l'adhésion est retirée** : elle ne se continue plus si
  l'élève est restreint. Un non-membre termine la partie des jeux déjà lancée.
- **Passations en attente à la mise en ligne** : elles sont closes avec un motif ; l'encadreur désigne le président.
- **Dernier encadreur qui part** : l'équipe reprend la main en secours, jusqu'au prochain encadreur actif.
- **Président restreint pour fiche incomplète** : il garde son poste ; l'encadreur peut le remplacer.
- **Élève restreint dans l'effectif du club** : il compte toujours dans les 21 élèves, pour ne pas suspendre un club.
- **Ancien élève** : règles actuelles inchangées ; la restriction ne le vise pas.
- **Changement d'établissement** : l'élève redevient non membre jusqu'à sa nouvelle validation.

## Hors périmètre

- Rendre obligatoires d'autres champs de la fiche, ou raccourcir l'inscription.
- Des droits propres aux postes du bureau.
- Les règles des comptes visiteurs et des joueurs sans compte ; les classements des encadreurs et des clubs.

## Questions ouvertes

Aucune. Tranchées le 2026-11-30 :

- **A. Points d'un non-membre** : il ne gagne aucun point (quiz, défi, articles, partages). Il garde ses +100 de
  bienvenue et ses points passés.
- **B. Club suspendu** : ses membres restent membres (ils jouent et se certifient) mais sortent du classement officiel.
- **C. Classement interne du club** : inchangé, sauf les élèves restreints qui en sortent.
