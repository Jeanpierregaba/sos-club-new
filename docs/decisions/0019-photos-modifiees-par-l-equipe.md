# 0019 — Photos des articles modifiées par l'équipe

- **Statut** : Accepté (spec 067)
- **Date** : 2026-12-07

## Contexte

Un article d'élève ou d'encadrant, et une actualité de club, n'appartiennent qu'à leur auteur : l'équipe peut
l'approuver, le faire corriger ou le refuser, jamais le modifier (spec 023). Les photos manquent souvent, sont floues
ou ne peuvent pas être publiées. Faire corriger l'article pour une photo prend des jours, et l'élève n'a parfois pas de
meilleure image. Le porteur du projet veut que l'équipe puisse ajouter, remplacer ou retirer les photos, aussi sur un
article déjà en ligne.

## Options envisagées

1. **Faire corriger par l'auteur** (l'existant) : l'auteur garde la main, mais c'est lent, et une photo problématique
   reste en ligne en attendant.
2. **L'équipe modifie la version soumise ou la version en ligne sur place** : simple, mais une version approuvée ne
   reflète plus ce qui a été publié, et l'historique ment.
3. **L'équipe modifie la version soumise avant sa décision, ou publie une nouvelle version pour un article en ligne**
   (retenu) : l'historique reste juste, et le changement est visible aussitôt.

## Décision

Option 3, tranchée par le porteur du projet le 2026-12-07 : droit « Modération : approuver » dans le périmètre DRE,
pour les articles personnels et les actualités de club, avec notification de l'auteur.

## Conséquences

- **Le contenu d'un auteur peut changer sans son action**, limité aux photos. Le texte, le titre et l'axe restent à
  l'auteur.
- Une révision des photos d'un article en ligne est publiée sans repasser par la file : la personne qui la fait est
  déjà habilitée à approuver. Elle ne donne ni ne retire de points, et ne change ni l'adresse ni la date de
  publication.
- L'attestation de consentement (Q8) est exigée du collaborateur pour chaque photo qu'il envoie, et conservée avec
  elle. `photo.auteur_id` désigne alors le collaborateur, et l'aperçu de modération marque la photo « Ajoutée par
  l'équipe » : celui qui approuve sait qui a attesté.
- Pas de changement pendant que l'auteur retravaille son article (brouillon ou correction) : ses photos et celles de
  l'équipe ne se mélangent jamais.
- Chaque changement est journalisé (ajout, remplacement, retrait, et légende, couverture ou ordre sans le texte), et
  l'auteur prévenu.
- Une photo retirée pendant la relecture, qu'aucune version n'utilise plus, reste sur le disque : la purge à 90 jours
  ne vise que les contenus refusés. Risque accepté, à reprendre par un balayage des photos sans version.
