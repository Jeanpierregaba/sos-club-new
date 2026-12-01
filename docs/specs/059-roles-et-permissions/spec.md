# 059 — Rôles et permissions des collaborateurs

## Objectif

Le super-administrateur ne peut pas reprendre un collaborateur pour changer son rôle ou ses informations de compte, et
la fiche où ses droits se modifient ne se trouve qu'en cliquant sur son nom. Les rôles sont figés dans le code.
Cette spec lui donne la gestion complète des accès. Elle prolonge les specs 015 et 055 et l'ADR-0008.

Tout reste réservé au super-administrateur : ces actions ne se délèguent pas.

## Comportement attendu

### 1. Retrouver et modifier un collaborateur

1. Dans la liste, chaque ligne a un bouton **Modifier** qui ouvre la fiche. Sur téléphone, la liste est en cartes.
2. La fiche a trois onglets : **Compte**, **Rôle et permissions**, **Sécurité**. L'adresse de la page retient l'onglet.
3. Les actions d'aujourd'hui (suspendre, révoquer, lien de mot de passe, double authentification) vont dans
   « Sécurité ».

### 2. Rôles (`/admin/collaborateurs/roles`)

1. La liste montre chaque rôle : nom, description, nombre de collaborateurs, nombre de droits et de droits sensibles.
   « Super-administrateur » y figure, en lecture seule.
2. On peut **créer**, **dupliquer**, **modifier**, **désactiver** et **réactiver** un rôle. Les 7 rôles actuels sont
   repris avec leurs droits et se modifient comme les autres. Rien n'est supprimé.
3. Avant d'enregistrer les droits d'un rôle, un aperçu montre les droits ajoutés et retirés, les collaborateurs touchés
   et ceux qui devront activer la double authentification. Un motif est obligatoire.

### 3. Rôle et permissions d'un collaborateur

1. **Il suit son rôle** : ses droits sont ceux du rôle et changent avec lui, tout de suite.
2. **Sur mesure** : dès qu'une case de sa grille diffère, il garde le rôle comme origine mais ne le suit plus. La fiche
   montre les écarts, et **Réaligner sur le rôle** le remet dans le premier cas.
3. Le super-administrateur peut lui donner un autre rôle, ou aucun. Un motif est obligatoire.
4. Le périmètre et la fin d'accès restent propres à chaque personne.

### 4. Informations du compte

1. **Nom, prénom et identifiant** : modifiables avec un motif, effet immédiat. Un changement d'identifiant est annoncé
   à la personne par e-mail. Pour un invité, l'identifiant n'existe pas encore.
2. **E-mail d'un compte activé** : le super-administrateur saisit son propre code de double authentification. La
   nouvelle adresse reçoit un lien valable 24 heures et l'ancienne est prévenue. Rien ne change avant l'ouverture du
   lien et le clic sur « Confirmer ». Ensuite, les sessions et les liens de mot de passe en cours sont coupés.
   La fiche montre la demande en attente, que l'on peut annuler.
3. **E-mail d'un invité** : il change tout de suite, et une nouvelle invitation remplace l'ancienne.
4. Le super-administrateur peut modifier ses propres informations par les mêmes règles.

### 5. Nommer ou retirer un super-administrateur

1. **Nommer** : compte actif, national, sans fin d'accès, double authentification active. Motif et code de
   l'auteur exigés.
2. **Retirer** : motif et code exigés ; on choisit en même temps le rôle ou les droits qui restent.
3. Jamais sur soi-même, et il en reste toujours au moins un. La personne est prévenue par e-mail.

## Critères d'acceptation

- [x] Après la migration, chaque collaborateur a exactement les droits qu'il avait. Celui dont les droits égalent
      ceux de son rôle le suit ; les autres sont sur mesure.
- [x] Étant donné un rôle suivi par deux personnes et une troisième sur mesure, quand un droit y est ajouté, alors les
      deux premières l'ont à leur requête suivante et la troisième non.
- [x] Un droit retiré d'un rôle est refusé (403) dès la requête suivante de ceux qui le suivent.
- [x] L'aperçu donne les mêmes personnes et les mêmes droits que l'enregistrement. Si le rôle a changé entre-temps,
      l'enregistrement est refusé (409).
- [x] Un rôle désactivé ne se donne plus ; ses collaborateurs gardent leurs droits.
- [x] Deux rôles ne peuvent pas porter le même nom, à la casse et aux accents près.
- [x] Ajuster la grille d'un collaborateur le rend sur mesure ; le réaligner lui rend les droits du rôle.
- [x] Un nouvel e-mail ne permet rien avant confirmation ; après, il remplace l'ancien, une seule fois, pendant
      24 heures. L'ancienne adresse a été prévenue dès la demande.
- [x] Changer un e-mail ou le statut de super-administrateur sans code juste est refusé ; les codes faux comptent dans
      la limite d'essais.
- [x] Pendant 24 heures après un changement d'e-mail, la réinitialisation de la double authentification de ce compte est
      refusée, et aucun droit sensible ne lui est ajouté. Pendant 24 heures après une réinitialisation, son e-mail ne
      change pas.
- [x] On ne peut ni se nommer, ni se retirer, ni changer ses propres droits. Deux retraits simultanés laissent
      toujours un super-administrateur.
- [x] Un collaborateur ordinaire reçoit 403 sur chaque route de cette spec, et l'essai est journalisé.
- [x] Chaque opération est au journal avec auteur, cible, avant, après et motif, sans jeton ni code.
- [ ] Les écrans sont utilisables à 375 px et au clavier.

## Cas limites et erreurs

- **E-mail ou identifiant déjà pris**, y compris entre la demande et la confirmation : refus clair, rien ne change.
- **E-mail qui ne part pas** : la demande n'est pas créée, et on peut réessayer.
- **Compte suspendu, révoqué ou accès terminé** avant la confirmation : lien invalide.
- **Messagerie qui ouvre les liens toute seule** : sans effet, il faut cliquer sur « Confirmer ».
- **Compte révoqué** : la fiche est en lecture seule.
- **Deux super-administrateurs modifient la même fiche ou le même rôle** : le second reçoit 409 et recharge.
- **Rôle sans aucun droit** : refusé.
- **Nouveau module ajouté plus tard au site** : aucun rôle ne le reçoit tout seul, sauf décision dans sa migration.
- **Modules « à venir »** : affichés à part, repliés.

## Hors périmètre

- Déléguer la gestion des collaborateurs ou des rôles.
- Supprimer un rôle ou un collaborateur.
- Les droits des encadreurs et des élèves.
- Des rôles propres à une DRE : le périmètre reste sur la personne.

## Questions ouvertes

Aucune. Tranché le 2026-12-01 : rôles créés et modifiés dans l'admin, collaborateurs qui suivent leur rôle, toutes les
informations modifiables avec e-mail confirmé, super-administrateurs nommés à l'écran avec garde-fous.
