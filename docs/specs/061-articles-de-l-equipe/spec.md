# 061 — Articles de l'équipe nationale et magazine réel

## Objectif

Aujourd'hui, trois écrans posent problème :

- le magazine (`/magazine`) affiche des articles fictifs écrits en dur, avec leurs compteurs inventés ;
- la section « Actualités » de l'accueil (« À la une », « C'est toi la star ! ») fait de même ;
- les vrais articles des élèves et des encadreurs (spec 023), et les actualités des clubs (spec 026), ne se lisent
  que sur `/articles`, une page que le menu ne montre pas.

L'équipe nationale, elle, ne peut rien publier.

Cette spec couvre trois besoins :

- les collaborateurs écrivent et publient des articles depuis l'espace administrateur, avec le droit « Contenus » ;
- le magazine et l'accueil montrent les vrais articles publiés, dont un « À la une » choisi par l'équipe ;
- les articles fictifs disparaissent.

La séparation du centre de modération par type de contenu fera l'objet de la spec suivante.

Décisions de l'utilisateur (2026-12-02) :

- **Droits.** Le module « Contenus et rubriques », déjà dans la grille des droits (spec 059), devient disponible :
  - « Créer » et « Modifier » servent à rédiger ;
  - « Approuver » publie sans passer par la file ;
  - l'article est signé « Équipe nationale des Clubs Santé ».
- **Magazine.** `/magazine` montre les vrais articles, rangés par rubriques qui sont les 7 axes. `/articles` y
  redirige, et `/articles/<adresse>` reste la page d'un article.
- **À la une.** L'équipe choisit l'article « À la une » ; à défaut, c'est le dernier publié.
- **Articles fictifs.** On les retire, avec leurs compteurs (« J'aime », vues).

## Comportement attendu

### Rédiger (espace administrateur)

1. Un collaborateur de **niveau national** qui a « Contenus : consulter » voit « Articles » dans le menu de l'espace
   administrateur. La page `/admin/articles` liste les articles de l'équipe : leur titre, leur état (brouillon, en
   relecture, à corriger, publié, retiré du site), leur axe, leur dernière modification et la mention « À la une ».
   Le droit est national seulement, comme le référentiel (spec 060) : un collaborateur de DRE ne voit pas cette page.
2. Avec « Contenus : créer », il ouvre « Écrire un article ». Il y saisit :
   - le titre ;
   - l'axe (un des 7) ;
   - un chapeau, c'est-à-dire un résumé court, obligatoire comme pour un article d'élève : les cartes du magazine
     et de l'accueil le montrent ;
   - le texte, avec la même mise en forme que les articles des élèves.

   Les photos fonctionnent comme dans la spec 024 : 5 au plus, une couverture, une légende, et l'attestation
   d'accord des personnes reconnaissables. L'article naît en brouillon.

3. Avec « Contenus : modifier », il modifie n'importe quel article de l'équipe, pas seulement les siens : un
   article de l'équipe appartient à l'équipe.
4. **Publier.** Avec « Contenus : approuver », le bouton « Publier » met l'article en ligne aussitôt :
   - l'article reçoit son adresse publique ;
   - la publication passe par le moteur de la spec 023 et apparaît dans l'historique de l'article ;
   - le journal d'audit la garde.
5. **Soumettre.** Sans « Approuver » mais avec « Contenus : soumettre », le bouton devient « Envoyer en
   relecture ». L'article entre alors dans la file de modération, comme celui d'un élève.
   - Seul un collaborateur qui a « Contenus : approuver » peut le décider : publier, demander une correction
     avec un motif, ou refuser avec un motif.
   - L'auteur et l'équipe retrouvent la décision et le motif sur la page de l'article.
6. **Modifier un article publié.** Le texte publié reste en ligne pendant qu'on prépare la nouvelle version.
   Celle-ci remplace la précédente :
   - dès qu'on publie, avec « Approuver » ;
   - à l'approbation, après une relecture.

   L'adresse ne change pas.

7. **Retirer du site.** Avec « Contenus : dépublier », on retire un article de l'équipe, avec un motif. Un
   article retiré peut être republié par un collaborateur qui a « Approuver ».
8. **Supprimer.** On supprime un brouillon qui n'a jamais été publié. Un article déjà publié ne se supprime pas
   (RULES : rien n'est supprimé) ; on le retire du site.
9. Aucun point n'est crédité pour un article de l'équipe.

### Signature et lecture publique

10. Un article de l'équipe est signé « Équipe nationale des Clubs Santé ». Le nom du collaborateur n'apparaît
    jamais publiquement ; le journal d'audit et l'historique de l'article le gardent.
11. Il se lit comme les autres sur `/articles/<adresse>` : photos, commentaires des élèves (spec 025),
    partages (spec 044).

### Magazine

12. `/magazine` liste tous les articles publiés, du plus récent au plus ancien :
    - ceux de l'équipe ;
    - ceux des élèves et des encadreurs ;
    - les actualités des clubs, marquées « Actualité du club ».
13. Les rubriques du magazine sont les 7 axes : un clic filtre la liste, un second clic montre tout. Le filtre
    est dans l'adresse (`/magazine?axe=…`), et un axe inconnu montre tout.
14. **Haut de la page.** L'article « À la une », s'il en existe un, s'affiche en grand. Sans filtre, c'est
    l'article choisi par l'équipe, sinon le plus récent ; avec un filtre, c'est le plus récent de l'axe.
15. **Liste.** Les articles suivants s'affichent en cartes, avec ces éléments :
    - la couverture, ou un visuel aux couleurs de l'axe ;
    - le titre et le début du texte ;
    - l'axe et la date ;
    - la signature.

    La liste charge 12 articles à la fois, avec un bouton « Voir plus ».

16. Les compteurs « J'aime » et vues disparaissent.
17. `/articles` redirige vers `/magazine` de façon permanente, en gardant l'axe. Les liens du site qui menaient à
    `/articles` mènent au magazine, y compris le fil d'Ariane d'un article.
18. Le cadre de la page est traduit en anglais et en allemand (ADR-0015) : titres, boutons, message « aucun
    article ». Les articles restent en français, marqués comme tels (`<ContenuEnFrancais />`).

### À la une

19. Un collaborateur national qui a « Contenus : approuver » met un article publié « À la une ». Cela peut être
    un article de l'équipe, un article d'élève ou d'encadreur, ou une actualité de club. Il le fait depuis la liste
    `/admin/articles` ou depuis un champ qui accepte l'adresse d'un article. Un seul article est à la une à la
    fois : en choisir un remplace le précédent. On peut aussi retirer le choix. Chaque changement est journalisé.
20. Un article à la une qui quitte le site (retiré, dépublié par la modération ou retiré par son auteur) perd sa
    place, et l'accueil revient au dernier publié.

### Accueil

21. La section « Actualités » de l'accueil lit les vrais articles :
    - le grand encart montre l'article à la une et mène à sa page ;
    - le carrousel « C'est toi la star ! » montre les 6 articles publiés suivants, sans répéter celui de la une ;
      chaque carte mène à son article ;
    - le lien « Toutes les actualités » mène au magazine.
22. **Peu d'articles.** S'il n'y a aucun article publié, la colonne des articles affiche un message et un lien
    vers le magazine. L'agenda reste à droite. Le carrousel n'est pas affiché tant qu'il reste moins de 3
    articles après la une.

### Nettoyage

23. Les articles fictifs du magazine et de l'accueil sont retirés :
    - leurs données en dur ;
    - leurs textes dans les trois langues ;
    - leurs compteurs ;
    - les images qui ne servent plus ailleurs.

## Critères d'acceptation

- [ ] Étant donné un collaborateur national avec « Contenus : créer » et « Approuver », quand il crée puis publie
      un article, alors l'article est public sur `/articles/<adresse>`, signé « Équipe nationale des Clubs Santé »,
      sans le nom du collaborateur, et le journal d'audit garde la publication.
- [ ] Étant donné un collaborateur avec « Créer » et « Soumettre » sans « Approuver », quand il envoie son article,
      alors l'article est dans la file de modération et n'est public qu'après la décision d'un collaborateur qui a
      « Contenus : approuver ». Un collaborateur qui a seulement « Modération : approuver » reçoit 403.
- [ ] Étant donné un collaborateur sans le droit demandé (consulter, créer, modifier, soumettre, approuver,
      dépublier), alors la route correspondante répond 403 ; un collaborateur de DRE reçoit 403 sur toutes.
      Un élève, un encadreur ou un visiteur reçoit 403, et une personne non connectée reçoit 401.
- [ ] Étant donné un article publié de l'équipe, quand on le modifie puis le publie, alors l'adresse et la date de
      première publication ne changent pas, et le nouveau texte remplace l'ancien.
- [ ] Étant donné un article de l'équipe retiré du site, alors il disparaît de `/magazine`, de l'accueil et de son
      adresse (404) ; republié, il revient à la même adresse.
- [ ] Étant donné un brouillon jamais publié, alors il peut être supprimé ; un article déjà publié ne le peut pas
      (409).
- [ ] Aucun mouvement de points n'est créé pour un article de l'équipe.
- [ ] Étant donné un article choisi « À la une », alors l'API publique le renvoie comme article à la une. Choisir
      un autre article remplace le premier. Quand l'article choisi quitte le site, le dernier publié prend sa
      place.
- [ ] Mettre un article à la une demande « Contenus : approuver ». Un article non publié, ou inconnu, est refusé
      (422 ou 404).
- [ ] `/magazine` affiche les articles de l'API, filtrables par axe dans l'adresse, 12 à la fois. La page n'affiche
      aucun article fictif ni aucun compteur « J'aime » ou vues.
- [ ] `/articles?axe=x` redirige de façon permanente vers `/magazine?axe=x`, et `/articles/<adresse>` répond
      toujours.
- [ ] L'accueil montre la une et les 6 articles suivants venant de l'API. Sans article, il affiche le message
      vide sans erreur.
- [ ] Les nouvelles clés de traduction existent dans les trois langues, et celles des articles fictifs sont
      supprimées (test des messages).
- [ ] La grille des droits montre « Contenus » comme disponible, avec une note qui dit ce que fait chaque action.

## Cas limites et erreurs

- **Modification simultanée.** Deux collaborateurs modifient le même article : le second reçoit 409, avec un
  message qui l'invite à recharger (verrou de version, comme pour les autres contenus).
- **Article en relecture.** On ne le modifie pas (409). L'équipe peut le reprendre en le retirant de la relecture.
- **Champs.** Titre vide ou trop long, axe inconnu, texte vide : 422 avec un message clair. Les limites sont les
  mêmes que pour un article d'élève.
- **Photos.** Sans attestation, la photo est refusée. Au-delà de 5 photos, ou pour un fichier trop gros ou d'un
  format refusé, les messages sont ceux de la spec 024.
- **À la une.** Choisir l'article déjà à la une ne change rien. Si deux collaborateurs choisissent en même temps,
  le dernier l'emporte, et une seule une existe toujours.
- **Signature d'un ancien collaborateur.** Un collaborateur désactivé (spec 059) laisse ses articles en ligne,
  toujours signés par l'équipe.
- **Accueil sans article.** Message vide, sans carte cassée ni erreur côté serveur. Si l'API ne répond pas,
  l'accueil s'affiche sans la section des articles plutôt que de tomber en erreur.
- **Filtre inconnu.** Pour un axe qui n'existe pas dans `/magazine?axe=`, la page montre tout.
- **Maintenance.** Pendant la maintenance, seuls les collaborateurs qui passent la maintenance (spec 060)
  écrivent.

## Hors périmètre

- La séparation du centre de modération par type de contenu (articles, commentaires, rapports, événements…) :
  spec suivante.
- Les compteurs de vues et les « J'aime ».
- La programmation d'une publication à une date future.
- La traduction des articles eux-mêmes.
- La recherche plein texte.
- Les articles régionaux écrits par une DRE.
- Plusieurs articles à la une, ou une une par axe.
- Les vidéos ou documents joints à un article. Une vidéo se publie dans la bibliothèque (spec 028).

## Questions ouvertes

Aucune. Les quatre points ont été tranchés le 2026-12-02, et la spec a été validée le même jour avec ses deux choix
par défaut :

- le droit est national seulement ;
- les droits « Contenus » déjà donnés à des rôles (gestionnaire de contenus, modérateur) deviennent effectifs
  tels quels.
