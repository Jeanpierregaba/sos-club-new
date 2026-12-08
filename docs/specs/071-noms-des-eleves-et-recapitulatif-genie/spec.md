# 071 — Noms officiels des élèves dans l'espace encadrant et récapitulatif de l'inscription Génie Imhotep

## Objectif

1. Les encadrants doivent reconnaître sans hésiter les élèves de leur établissement. Dans « Mon Club Santé », ils ne
   voient aujourd'hui que le pseudonyme et la classe (décision 4 de la spec 033) : difficile de confirmer une
   inscription, de désigner le président ou d'attribuer un poste du bureau. Ils verront désormais le prénom et le nom
   officiels de l'élève (ceux de son compte), sa classe, et son pseudonyme en second.
2. Quand un club envoie son inscription au Championnat Génie Imhotep (spec 068), les encadrants inscrits sur la fiche
   (1 à 3) reçoivent par e-mail un récapitulatif complet de ce qui a été envoyé.

## Comportement attendu

**Noms des élèves (espace « Mon Club Santé » de l'encadrant)**

- Élèves à confirmer : « Prénom Nom », puis la classe, la date d'inscription et le pseudonyme.
- Élèves confirmés : même présentation, avec le badge Président ou le poste.
- Bureau : le président et chaque poste attribué s'affichent par « Prénom Nom ».
- Désigner un président ou attribuer un poste : la liste de choix montre « Prénom Nom (classe, pseudonyme) ».
- Réinitialiser le mot de passe d'un élève, confirmer, refuser, retirer : les libellés et dialogues nomment l'élève par
  son prénom et son nom.
- Championnat Génie Imhotep, choix des titulaires et remplaçants : même format « Prénom Nom (classe, pseudonyme) »
  (aujourd'hui « Nom Prénom »).
- Rien ne change ailleurs : le public ne voit toujours que le pseudonyme (classements, forums, palmarès), et l'espace
  élève reste tel que fixé par la spec 070.

**Récapitulatif de l'inscription Génie Imhotep**

- Dès qu'un encadrant envoie la fiche (première fois, nouvel envoi après une demande de correction, ou modification
  d'une fiche déjà envoyée ou validée, qui repart alors en validation), chaque encadrant inscrit sur la fiche reçoit
  le même récapitulatif. Un simple brouillon enregistré n'envoie rien.
- Contenu : édition, club, établissement, DRE, commune, chef d'établissement (nom, téléphone, e-mail), titulaires puis
  remplaçants (prénom, nom, classe, contact saisi), encadrants (prénom, nom, téléphone), date d'envoi et nom de qui a
  envoyé. L'e-mail précise que l'inscription attend la validation de l'équipe nationale et qu'elle reste modifiable
  depuis l'espace du club tant que les inscriptions sont ouvertes, avec un lien vers cette page.
- Un e-mail qui ne part pas n'annule pas l'envoi de l'inscription.

## Critères d'acceptation

- [ ] Étant donné un encadrant rattaché, quand il ouvre la liste des élèves de son club, alors l'API renvoie pour
  chaque élève à confirmer et confirmé son prénom, son nom, sa classe et son pseudonyme.
- [ ] Étant donné un club avec un président et des postes attribués, quand l'encadrant ouvre son club, alors l'API
  renvoie le prénom et le nom du président et de chaque titulaire de poste.
- [ ] Étant donné un élève ou un encadrant d'un autre club, quand il appelle ces routes, alors il ne reçoit aucun nom
  (même réponse qu'aujourd'hui : 403 ou 404).
- [ ] Étant donné l'espace encadrant, quand il s'affiche, alors chaque élève est présenté « Prénom Nom », avec classe
  et pseudonyme, dans les listes, le bureau et la liste de choix.
- [ ] Étant donné une fiche Génie complète, quand un encadrant l'envoie, alors chaque encadrant inscrit sur la fiche
  avec une adresse e-mail reçoit un e-mail contenant les titulaires, remplaçants, contacts, encadrants et le chef
  d'établissement.
- [ ] Étant donné une fiche renvoyée pour correction, quand un encadrant l'envoie de nouveau, alors le récapitulatif
  repart, à jour.
- [ ] Étant donné un serveur d'e-mail indisponible, quand l'encadrant envoie la fiche, alors l'envoi réussit et
  l'inscription est bien « envoyée ».

## Cas limites et erreurs

- Encadrant inscrit sans adresse e-mail : impossible (adresse obligatoire pour un encadrant) ; il serait ignoré.
- Encadrant inscrit qui n'est plus rattaché au club : l'envoi est déjà refusé par la vérification de la fiche (spec
  068) ; aucun e-mail.
- Élève effacé présent sur la fiche : l'envoi est déjà refusé (fiche incomplète) ; s'il apparaissait, il serait
  « Ancien membre », sans contact.
- Envoi refusé (fiche incomplète, inscriptions fermées, version périmée) : aucun e-mail.
- Caractères spéciaux dans les noms ou les contacts : échappés dans la version HTML de l'e-mail.
- Élève en cours de suppression (spec 063) : il n'apparaît déjà plus dans les élèves du club ; inchangé.

## Hors périmètre

- Aucun changement de l'affichage public ni de l'espace élève.
- Aucune fiche d'adhésion (spec 030) ni coordonnée d'élève dans l'espace « Mon Club Santé ».
- Pas d'e-mail à la validation ou au renvoi par l'équipe : la notification dans le site existe déjà (spec 068).
- Pas d'e-mail au chef d'établissement.

## Décisions (2026-12-08)

1. Affichage : « Prénom Nom », classe, puis pseudonyme en second.
2. Le récapitulatif part à chaque envoi de la fiche, y compris après correction.
3. Le récapitulatif contient tout, contacts des élèves compris : les encadrants les ont eux-mêmes saisis.
4. Les élèves en attente de confirmation sont nommés aux encadrants du club : c'est ce qui leur permet de vérifier
   l'inscription. L'ADR-0022 est amendé en ce sens, et la décision 4 de la spec 033 est remplacée.

## Questions ouvertes

Aucune.
