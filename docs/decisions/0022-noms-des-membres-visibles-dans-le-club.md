# 0022 — Noms, prénoms et classes des membres visibles dans le club

- **Statut** : Accepté (spec 070, décision du 2026-12-08)
- **Date** : 2026-12-08

## Contexte

Depuis Q20 (`docs/PRD.md`), un élève n'apparaît hors de l'admin que par son pseudonyme. La liste des membres d'un
club, en pseudonymes, n'est visible que de ses membres, de ses encadrants et de l'équipe (`docs/RULES.md`).

L'équipe nationale veut qu'en ouvrant la fiche d'un club on voie ses membres par leurs nom, prénom et classe, et le
bureau. Dans un établissement, les membres d'un club se connaissent : ils sont dans les mêmes classes et se
réunissent ensemble. Le pseudonyme sert à protéger l'élève face au public, pas face à ses camarades de club.

## Options envisagées

1. **Rendre la liste publique** : refusé. Le nom complet d'un élève mineur serait exposé à tout visiteur, contre
   RULES et la protection des données (IPDCP).
2. **Noms visibles des seuls encadrants et de l'équipe** : sûr, mais les élèves ne voient toujours pas qui est dans
   leur club ni qui tient le bureau.
3. **Noms visibles des membres connectés du club, de ses encadrants et de l'équipe habilitée** (retenu) : même
   cercle que la liste actuelle en pseudonymes, avec plus de détails.

## Décision

Sur la fiche d'un club, une section « Membres et bureau » montre le prénom, le nom, la classe et le poste de chaque
élève affilié, ainsi que le bureau. Elle est réservée à ceux qui ont une session et qui sont :

- élève affilié au club (affiliation active), ou son président ;
- encadrant rattaché au club ;
- collaborateur de l'équipe avec « Clubs : consulter » sur la DRE du club (ou national).

Pour tout autre, l'API répond 404 et la page ne montre qu'une phrase. Rien n'est servi en public ni mis en cache. La
fiche publique ne contient aucune donnée d'élève, pas même un pseudonyme.

Les encadrants, adultes, apparaissent sous leur prénom et leur nom sur la fiche publique, avec leur fonction, sans
coordonnées.

Aucune coordonnée d'élève (téléphone, email) n'est montrée, et rien ne permet de contacter un élève depuis cette
section (RULES : pas de messagerie privée sans ADR).

## Conséquences

- `docs/RULES.md` et PRD Q20 sont amendés. Le pseudonyme reste la seule identité publique, et le nom complet devient
  visible dans le cercle du club.
- Un élève qui ne veut pas que ses camarades voient son nom n'a pas d'option de retrait. Il peut quitter le club ou
  demander l'effacement (spec 063). À revoir si l'IPDCP ou le juriste le demande.
- La route `/clubs/{id}/vie` vérifie l'accès à chaque appel (ADR-0003). Un test fixe la matrice d'accès.

## Amendement du 2026-12-08 (spec 071)

Dans leur espace « Mon Club Santé », les encadrants rattachés voient aussi par leur prénom et leur nom les élèves
**en attente de confirmation** dans leur club : c'est ce qui leur permet de vérifier que l'élève est bien inscrit
dans l'établissement. Ils voient aussi la classe et le pseudonyme, jamais la fiche d'adhésion ni les coordonnées. La
décision 4 de la spec 033 (pseudonyme et classe seulement) est remplacée.

Le récapitulatif de l'inscription au Championnat Génie Imhotep, envoyé par e-mail aux seuls encadrants inscrits
sur la fiche, contient les noms, classes et contacts des élèves que ces encadrants ont eux-mêmes saisis (spec 071,
décision 3). Ce n'est pas un moyen de contacter un élève depuis la plateforme.
