# 062 — Commentaires publiés d'office et articles suivants sur l'accueil

## Objectif

Les commentaires sous les articles paraissent dès leur envoi, sans passer par la file de modération. L'équipe garde
la main après coup : un collaborateur qui a le droit « Modération : Supprimer » retire un commentaire depuis la page
de l'article. Sur l'accueil, les articles qui suivent la une redeviennent visibles même quand il y en a peu.

Décisions du porteur du projet (2026-12-02) : publication d'office pour tous (élèves et encadreurs), avec le filtre
des coordonnées des forums à l'envoi ; retrait par le droit « Modération : Supprimer » ; un commentaire retiré est
conservé, jamais effacé ; accueil en cartes fixes sous 3 articles suivants, en carrousel à partir de 3.
Cette décision assouplit la règle « rien de public sans modération » pour les seuls commentaires :
[ADR-0018](../../decisions/0018-commentaires-publies-d-office.md).

## Comportement attendu

**Commenter (élève actif ou encadreur vérifié)**
1. Sous un article publié, j'écris mon commentaire et je l'envoie.
2. S'il contient un numéro de téléphone, un e-mail, un lien ou un identifiant de réseau social, il est refusé avec le
   même message que dans les forums, et rien n'est enregistré.
3. Sinon il paraît aussitôt sous l'article, signé comme aujourd'hui (pseudonyme et club s'il le choisit pour un
   élève). Le message de confirmation dit « Ton commentaire est publié ».
4. Les points du commentaire sont crédités à la publication, avec le plafond du jour actuel ; le rédacteur de
   l'article est prévenu comme aujourd'hui.
5. Je peux toujours retirer mon commentaire depuis « Mes commentaires ».

**Retirer un commentaire (collaborateur avec « Modération : Supprimer »)**
1. Sur la page de l'article, connecté à mon compte de l'équipe, je vois « Retirer » sous chaque commentaire. Seuls
   ceux de mon périmètre (national, ou ma DRE) se retirent : la liste publique ne dit pas d'où vient un commentaire,
   donc l'API répond qu'il n'est pas dans mon périmètre, et la liste se recharge.
2. Je saisis un motif (10 caractères au moins) et je confirme.
3. Le commentaire disparaît du site. Il reste en base et dans le journal ; son auteur est prévenu avec le motif et
   le voit « retiré » dans « Mes commentaires ».

**Accueil**
- Sous la une, les articles suivants (6 au plus) : 1 ou 2 en cartes fixes, 3 ou plus en carrousel continu, comme
  aujourd'hui. Sans article suivant, rien sous la une.

## Critères d'acceptation

- [ ] Étant donné un élève actif, quand il envoie un commentaire valide, alors l'API répond « publié » et le
      commentaire figure aussitôt dans la liste publique de l'article.
- [ ] Étant donné un encadreur vérifié, même chose.
- [ ] Étant donné un texte avec un téléphone, un e-mail, un lien ou un identifiant de réseau, alors l'envoi est
      refusé (422, message des forums) et aucun contenu n'est créé.
- [ ] Un commentaire publié d'office crédite ses points (plafond de 5 par jour inchangé) et prévient le rédacteur.
- [ ] Un nouveau commentaire n'entre plus dans la file de modération.
- [ ] Étant donné un collaborateur avec « Modération : Supprimer », quand il retire un commentaire avec un motif
      suffisant, alors le commentaire quitte la liste publique, reste en base à l'état « dépublié », une décision et
      une ligne de journal sont écrites, et l'auteur reçoit une notification avec le motif.
- [ ] Sans ce droit : 403. Hors de sa DRE : 404. Motif trop court : 422. Commentaire déjà retiré : 409.
      Identifiant qui n'est pas un commentaire : 404.
- [ ] Le bouton « Retirer » ne s'affiche que pour un collaborateur qui a le droit ; jamais pour un visiteur, un
      élève ou un encadreur.
- [ ] Accueil : 1 ou 2 articles suivants s'affichent en cartes fixes ; 3 ou plus en carrousel ; 0, rien.

## Cas limites et erreurs

- Double envoi du même texte en moins d'une minute : le premier commentaire est renvoyé, rien n'est republié
  (inchangé).
- Plus de 20 envois dans la journée : 429 (inchangé).
- Compte suspendu ou encadreur plus vérifié au moment de l'envoi : refus, rien n'est publié.
- Article dépublié entre l'ouverture et l'envoi : 404 (inchangé).
- Deux collaborateurs retirent le même commentaire en même temps : le second reçoit 409.
- Commentaires déjà en attente au déploiement : ils restent dans la file et se décident comme avant.
- Caractères déguisés (pleine chasse, chiffres entourés, caractères invisibles) : normalisés par le filtre des
  forums avant le contrôle.

## Hors périmètre

- Le signalement d'un commentaire par les lecteurs.
- La séparation du centre de modération (spec suivante).
- Le retrait de plusieurs commentaires à la fois, la modification d'un commentaire.

## Questions ouvertes

Aucune.
