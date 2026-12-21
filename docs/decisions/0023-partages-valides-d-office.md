# 0023 — Partages d'articles validés d'office, retirés après coup

- **Statut** : Accepté
- **Date** : 2026-12-21

## Contexte

Depuis la spec 044 (Q23), un élève ou un encadrant qui partage un article déclare le lien de sa publication, et un
modérateur l'ouvre avant que les points soient crédités. Les partages encombrent la file « À modérer » et sa pastille,
alors qu'ils ne publient rien sur le site. Le porteur du projet demande qu'ils ne comptent plus comme des contenus à
modérer.

## Options envisagées

1. **Garder la vérification, sans la compter** : les points restent sûrs, mais des déclarations attendraient sans que
   rien ne le signale.
2. **Valider d'office, avec retrait par l'équipe** : points immédiats ; un faux lien rapporte des points tant que
   personne ne le retire.
3. **Vérifier le lien automatiquement** auprès des réseaux : les quatre réseaux bloquent ces lectures ou demandent un
   accès d'application, et l'API ne visite aucun lien fourni par un utilisateur.

## Décision

Le porteur du projet a retenu l'option 2, le 2026-12-21 : un partage est validé et ses points crédités dès la
déclaration. **Remplace la réponse à Q23** (« un modérateur le vérifie »).

## Conséquences

- Garde-fous à l'envoi, inchangés : lien `https` du bon réseau, jamais déclaré deux fois, une fois par réseau (son
  article) ou par article (republication), 3 déclarations par jour, retraits compris.
- L'équipe retire un faux partage, avec un motif. Ses points sont annulés au registre, part du club comprise (une
  ligne négative, ADR-0004), et l'auteur est prévenu. Il faut « Modération : dépublier » et « Partages : approuver ».
- Un partage retiré ne se remet pas en ligne. La personne peut en déclarer un autre, qui rapporte les points : la clé
  du registre porte alors l'identifiant de la nouvelle déclaration.
- Les déclarations en attente au déploiement se décident encore à la main, dans l'onglet « Commentaires et partages ».
- Risque accepté : un faux lien non repéré garde ses points. Trois déclarations par jour bornent l'abus.
