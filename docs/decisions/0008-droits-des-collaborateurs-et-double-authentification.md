# 0008 — Droits des collaborateurs et double authentification

- **Statut** : Proposé
- **Date** : 2026-11-04

## Contexte

Le cahier des charges de l'espace administrateur (03/11/2026) demande :

- des comptes nominatifs pour l'équipe de gestion ;
- des droits par module et par action, et non de simples rôles ;
- un périmètre national ou limité à une DRE ;
- la double authentification pour les droits sensibles ;
- un journal que personne ne peut altérer ;
- des exports nominatifs tracés.

Jusqu'ici, un seul rôle `admin` donnait tous les droits (ADR-0003, spec 001).

## Options envisagées

- **Rôles fixes** (modérateur, analyste…) codés en dur. C'est simple, mais le CDC exige des droits
  granulaires et cumulables : chaque nouveau besoin imposerait un nouveau rôle.
- **Matrice de permissions (module, action) par collaborateur, avec des rôles qui ne sont que des
  préréglages.** Retenu : c'est fidèle au CDC, se vérifie simplement côté serveur et reste lisible dans une
  grille.
- **Service d'identité externe** (Keycloak, Auth0) : la double authentification et les rôles seraient
  fournis, mais il y aurait un service de plus à héberger, ou des données confiées à un tiers. Rejeté pour
  les mêmes raisons que l'ADR-0003.

## Décision

- **Rôle et profil.** Un collaborateur garde le rôle `admin` de `utilisateur`. Une table `collaborateur`
  porte son profil de gestion : périmètre, fin d'accès, super-administrateur ou non.
- **Droits.** Une table `permission` contient ses couples (module, action). Le super-administrateur a tous
  les droits sans ligne de permission.
- **Contrôle.** Chaque route d'administration vérifie un couple précis. Le contrôle vérifie aussi le
  compte actif, la date de fin d'accès, le périmètre et la double authentification si le collaborateur
  a un droit sensible.
- **Double authentification.** Codes TOTP (RFC 6238) générés par `pyotp`. Le secret est chiffré en base
  avec `cryptography` (Fernet), avec une clé fournie par l'environnement. L'étape refuse le rejeu d'un code
  déjà utilisé, et 10 codes de secours à usage unique sont stockés hachés.
- **Journal d'audit.** Une table en ajout seul, protégée par un déclencheur PostgreSQL qui refuse
  `UPDATE` et `DELETE`.

## Conséquences

- Les modules à venir (modération, quiz, points…) ajoutent leurs propres actions au catalogue des
  permissions, sans changer le mécanisme.
- Le périmètre DRE est stocké comme identifiant de DRE en attendant le référentiel de la spec 003. Une
  migration le reliera à la table des DRE.
- Il faut une variable `CLE_CHIFFREMENT` en production. La perdre rend inutilisables les doubles
  authentifications déjà activées : chacune devra être réinitialisée par le super-administrateur.
- Le déclencheur du journal empêche aussi les corrections par SQL ordinaire. Une purge légale future devra
  passer par une migration explicite et tracée.
- Le journal garde quelques données nominatives qu'il ne pourra pas effacer : l'e-mail d'un invité et les
  motifs saisis. Le texte des recherches d'export, lui, n'y est jamais écrit. Une durée de conservation est à
  fixer avec un juriste (question Q8 du PRD, § 16 du CDC admin) ; la purge passera alors par une migration
  tracée.

## Note du 2026-11-04 : vérification des encadreurs par DRE (spec 018)

Les données nominatives restent réservées au périmètre national, avec une exception limitée : le module
`encadreurs` (`consulter`, `approuver`). Un collaborateur de DRE y voit le nom, l'e-mail et le téléphone des
seuls encadreurs inscrits dans un établissement de sa DRE, pour vérifier leur inscription, comme la
validation des affiliations par la DRE (Q18). Le périmètre se lit sur l'établissement actuel, sous verrou, au
moment de la décision ; hors de sa DRE, la demande lui est introuvable (404). `approuver` est un droit
sensible : il exige la double authentification. L'annuaire des inscrits reste national.

## Note du 2026-11-05 : file des clubs et passations (spec 019)

Le module `clubs` (`consulter`, `approuver`) reprend exactement le même mécanisme que `encadreurs`
(spec 018) : `consulter` et `approuver` y sont des droits sensibles, qui exigent la double
authentification. La file `/admin/clubs` est filtrée par la DRE de l'établissement du club (sous
verrou, au moment de la décision) ; hors de sa DRE, la demande est introuvable (404) et une action
sans double authentification répond 403. Les consultations de la file ne sont pas journalisées ;
seules les décisions le sont (`club_active`, `club_refuse`, `club_passation`, dont la validation ou
le refus d'une passation, avec avant/après). Le gestionnaire des clubs et DRE reçoit
(`clubs`, approuver) en plus de (`clubs`, consulter), comme pour les encadreurs.

## Note du 2026-11-30 : décisions rendues aux encadreurs (spec 053, ADR-0016)

L'équipe ne valide plus les passations. Les adhésions, la présidence et le bureau se décident dans le club ; le
module `clubs` (`approuver`) ne permet d'y décider que lorsque le club n'a aucun encadreur actif, dans le même
périmètre et avec la même double authentification (409 sinon).

## Note du 2026-12-01 : les rôles deviennent des données (spec 059)

Les rôles ne sont plus de simples préréglages du code : le super-administrateur les crée et les modifie. La table
`permission` reste la seule source des droits effectifs, lue à chaque requête. Enregistrer un rôle réécrit, dans la même
transaction, les permissions des collaborateurs qui le suivent ; ceux qui sont « sur mesure » ne bougent pas. Le catalogue
des modules et des actions reste dans le code : un nouveau module n'entre dans aucun rôle sans une migration qui le décide.

Verrous, toujours dans cet ordre : le rôle, les super-administrateurs, les collaborateurs par identifiant, le compte.

Un super-administrateur compromis pourrait détourner un autre compte en changeant son adresse puis en réinitialisant sa
double authentification. Changer une adresse exige donc son code, prévient l'ancienne adresse et protège la double
authentification du compte pendant 24 heures ; un compte qui doit l'avoir et ne l'a pas ne change pas d'adresse. L'ordre
inverse est fermé aussi : pas de changement d'adresse pendant 24 heures après une réinitialisation, et aucun droit
sensible ajouté pendant 24 heures après un changement d'adresse. La personne est prévenue des deux. Risque accepté : après 24 heures sans réaction de la personne prévenue, le détournement redevient possible.

## Note du 2026-12-02 : catalogue complet des droits (spec 060)

Trois zones longtemps réservées au super-administrateur deviennent des modules : `activite` (consulter, exporter),
`maintenance` (consulter, modifier) et `referentiel` (créer, modifier les DRE, IESG, axes et types d'activité). Elles
exigent le périmètre national ; « Maintenance : modifier » et « Référentiel » sont sensibles. Qui a « Maintenance :
modifier », au niveau national et avec la double authentification active, traverse la maintenance comme le
super-administrateur, sinon il ne pourrait plus la lever. Suspendre une carte passe de « Inscrits : modifier » à
« Cartes : modifier », recopié par la migration pour que personne ne perde rien.

La gestion des collaborateurs et des rôles reste réservée : la déléguer permettrait de se donner tous les droits. Elle
est désormais affichée sous la grille, sans case à cocher, et l'API refuse de la donner. Chaque module qui emprunte un
droit ailleurs le dit sous son nom.
