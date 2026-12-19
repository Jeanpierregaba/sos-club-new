# 077 — Revalider un encadrant qui change d'établissement

## Objectif

Un encadrant n'accède aux données de ses élèves qu'après la validation de son compte par l'équipe (PRD, R3). Cette
validation porte sur la personne **et** sur son établissement. Or un encadrant déjà validé peut changer
d'établissement depuis son profil : il est aussitôt rattaché au club du nouvel établissement et voit le nom de ses
élèves, sans que personne n'ait vérifié qu'il y travaille.

Désormais, un encadrant validé qui change d'établissement repasse par la validation de l'équipe, comme à son
inscription. Cette spec amende la spec 033 (« un encadrant vérifié suit son établissement »).

## Comportement attendu

### L'encadrant

1. Dans « Modifier mon profil », dès qu'il choisit un autre établissement, un avertissement s'affiche : « Si tu
   changes d'établissement, l'équipe doit de nouveau valider ton compte. En attendant, tu quittes ton club actuel et
   tu n'as plus accès à Mon Club Santé. » Le bouton devient « Changer d'établissement ».
2. Il enregistre. Aussitôt :
   - son compte repasse « en attente », à la fin de la file ;
   - il quitte le club de son ancien établissement, qui est recalculé (il peut passer en régularisation, comme
     aujourd'hui quand un encadrant part) ;
   - il n'est **pas** rattaché au club du nouvel établissement ;
   - sa carte d'encadrant n'est plus valide.
3. Son espace affiche « Ton changement d'établissement est en cours de vérification », avec l'ancien et le nouvel
   établissement et la date de la demande. Il peut se connecter, corriger son profil, changer son mot de passe et le
   réinitialiser par e-mail. Ses points sont gardés ; ils s'affichent de nouveau après la validation.
4. Changer la fonction, la discipline ou le téléphone, sans changer d'établissement, ne demande aucune validation.

### L'équipe

5. La demande arrive dans « Encadrants à vérifier », et le compteur augmente, comme pour une inscription. Elle porte
   l'étiquette « Changement d'établissement » et montre l'**ancien** établissement (avec son IESG et sa DRE) et le
   **nouveau**.
6. **Valider** : l'encadrant redevient actif, il est rattaché au club du nouvel établissement et sa carte est de
   nouveau valide. Les points de bienvenue ne sont pas donnés une seconde fois.
7. **Refuser**, avec un motif : l'encadrant passe à l'état « refusé ». Il n'est pas remis d'office dans son ancien
   établissement. Il lit le motif, corrige son établissement (il peut remettre l'ancien), puis renvoie sa demande.
8. La fiche de l'inscrit montre aussi l'ancien établissement tant que le changement n'est pas validé.

### Périmètre des administrateurs de DRE

La demande suit le **nouvel** établissement : c'est la DRE du nouvel établissement, ou le niveau national, qui la voit
et la décide. La DRE de l'ancien établissement ne la voit pas.

### Notifications et journal

- À la décision, l'encadrant reçoit une notification sur le site et un e-mail qui parlent de son changement
  d'établissement (et non de son inscription).
- Le journal d'audit reçoit « Changement d'établissement à valider » (auteur : l'encadrant, avec l'ancien et le nouvel
  établissement), puis « Encadrant activé » ou « Encadrant refusé », où le changement est mentionné.

### Changement fait par l'équipe

Aucune revalidation. Le seul cas qui existe est la fusion de deux établissements (spec 042) : les encadrants de
l'établissement absorbé suivent l'établissement gardé et restent actifs.

## Critères d'acceptation

- [x] Étant donné un encadrant actif, quand il change d'établissement depuis son profil, alors son état est « en
      attente », son rattachement est clos, l'ancien club est recalculé et aucun rattachement n'est créé dans le
      nouveau club.
- [x] Étant donné cet encadrant en attente, quand il appelle « Mon Club Santé » de l'ancien ou du nouveau club, alors
      l'API répond 403, et sa carte n'est plus valide.
- [x] Étant donné un encadrant actif, quand il change sa fonction, sa discipline ou son téléphone, ou renvoie le même
      établissement, alors il reste actif et rattaché.
- [x] Étant donné la demande, quand l'équipe ouvre la file, alors elle voit l'ancien et le nouvel établissement ; une
      inscription ordinaire n'a pas d'ancien établissement.
- [x] Quand l'équipe valide, alors l'encadrant est actif, rattaché au seul club du nouvel établissement, et sa
      bienvenue n'est créditée qu'une fois.
- [x] Quand l'équipe refuse, alors l'encadrant est « refusé », sans rattachement ; il peut remettre son ancien
      établissement et renvoyer sa demande, qui attend de nouveau une décision.
- [x] Étant donné un changement vers une autre DRE, alors le collaborateur de la nouvelle DRE voit et décide la
      demande, et celui de l'ancienne reçoit 404.
- [x] La décision crée une notification et envoie un e-mail propres au changement d'établissement.
- [x] Le journal contient le changement, avec l'ancien et le nouvel établissement, et il est rangé dans la bonne
      catégorie avec un libellé en français.
- [x] Étant donné une fusion d'établissements, alors les encadrants déplacés restent actifs.
- [x] Un encadrant en attente de revalidation, ou refusé après un changement, peut réinitialiser son mot de passe par
      e-mail ; un encadrant jamais validé ne le peut toujours pas.
- [x] Le dialogue du profil avertit avant le changement, et l'espace montre le bon message dans chaque état.

## Cas limites et erreurs

- **Changement vers un établissement désactivé ou inconnu** : refusé, l'encadrant reste actif et rattaché.
- **Retour à l'ancien établissement avant la décision** : possible, mais la demande reste en attente ; l'équipe voit
  « Retour à son établissement ».
- **Deuxième changement pendant l'attente** : l'ancien établissement affiché reste celui où il a été validé. La demande
  garde sa place dans la file, comme pour une inscription corrigée aujourd'hui.
- **Changement pendant que l'équipe décide** : la décision prise sur l'ancienne version du profil est refusée (409),
  comme aujourd'hui.
- **Encadrant jamais validé** (en attente ou refusé) : rien ne change pour lui.
- **Dernier encadrant du club** : le changement n'est pas bloqué ; le club reste sans encadrant actif et l'équipe y
  prend le relais (spec 053).
- **Ancien établissement fusionné pendant l'attente** : l'ancien établissement affiché devient l'établissement gardé.
- **Contenu de l'encadrant en modération pendant l'attente** : il ne peut pas être approuvé tant que son auteur n'est
  pas de nouveau validé (409, règle de la spec 023) ; il reste dans la file.
- **Encadrant refusé qui supprime son compte** : il est effacé comme les autres ; le motif du refus disparaît.

## Hors périmètre

- Les encadrants qui ont déjà changé d'établissement avant cette livraison : rien n'est fait d'office. Leurs
  changements restent lisibles au journal (« Profil d'encadrant modifié »).
- Permettre à l'équipe de changer l'établissement d'un encadrant depuis sa fiche. Si cela s'ajoute un jour, ce
  changement ne demandera pas de revalidation.
- Les élèves : leur changement d'établissement demande déjà la confirmation d'un encadrant du nouveau club.
- Proposer un établissement absent de la liste depuis le profil.
- Prévenir les administrateurs par e-mail à chaque demande.

## Questions ouvertes

Aucune. Tranché le 2026-12-19 :

- après un refus, l'encadrant reste refusé, sans retour automatique à l'ancien établissement ;
- revenir à l'ancien établissement avant la décision demande aussi la validation de l'équipe ;
- aucun effet rétroactif sur les changements passés.
