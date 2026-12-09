# 073 — Bibliothèque publiée en un clic et filtre des clubs plus visible

## Objectif

1. La bibliothèque ne mentionne plus la personne qui a validé un document, et le circuit de validation disparaît :
   dès qu'un document est publié, il part en ligne. Avant cette spec, un collaborateur préparait et soumettait un
   document, un autre le publiait en nommant le validateur médical (spec 028), et seul le super administrateur
   pouvait publier seul (spec 069, ADR-0021).
2. Sur la carte des clubs, le filtre « Tous les établissements / Club actif / Club en constitution » est une petite
   liste déroulante qu'on ne remarque pas. Il devient une barre de trois choix bien visible.

Décisions du porteur du projet le 2026-12-09.

## Comportement attendu

### Bibliothèque

1. Un document a trois états : brouillon, publié, dépublié. L'état « soumis » disparaît, ainsi que les actions
   « Soumettre », « Approuver » et « Refuser ». « Reprendre en brouillon » ne vaut plus que pour un document
   dépublié.
2. Un collaborateur qui a le droit « Bibliothèque : approuver » (droit sensible, double authentification) publie un
   brouillon prêt en un clic : il est aussitôt en ligne. Il peut publier un document qu'il a lui-même préparé.
3. Un brouillon est prêt quand il a son PDF, et sa couverture pour un magazine (règle inchangée).
4. Les collaborateurs qui n'ont que les droits de préparation (consulter, créer, modifier) préparent des brouillons ;
   le bouton « Publier » ne leur apparaît pas, et l'API les refuse (403).
5. Aucun nom ni aucune qualité de validateur n'est demandé à la publication, ni affiché : ni sur la page publique de
   la bibliothèque, ni sur la fiche d'un document, ni dans l'admin.
6. Dépublier, republier un document dépublié, modifier un brouillon : inchangés.
7. Chaque publication est inscrite au journal d'audit (`bibliotheque_publiee`).
8. À la mise en service, un document « soumis » redevient brouillon : rien ne part en ligne sans un clic.
9. Les noms et qualités déjà saisis restent en base comme historique, sans être lus ni affichés. Pour que la version
   précédente de l'API reste utilisable en cas de retour arrière du déploiement, chaque publication écrit un
   validateur neutre (« Équipe nationale »), lui non plus jamais renvoyé par l'API.
9 bis. À la publication ou à la dépublication, tous ceux qui ont contribué au document (création, modification,
   dépôt), sauf l'auteur de la décision, reçoivent une notification.

### Filtre de la carte des clubs

10. Au-dessus des types d'établissement, une barre de trois boutons arrondis : « Tous les établissements »,
    « Club actif », « Club en constitution » (libellés déjà traduits). Chacun a une pastille de couleur (gris, vert,
    soleil, comme les pastilles de la liste) et son nombre
    d'établissements dans l'IESG affiché. Le choix en cours est plein, en bleu.
11. Le comportement du filtre ne change pas : choisir un état remet le type à « Tous » et replie la liste.
12. Le libellé « État du club » est au-dessus de la barre ; dans une colonne étroite ou sur mobile, les boutons
    passent à la ligne (choisi au navigateur : plus lisible qu'une barre qui défile et cache un choix).
13. Libellés en français, anglais et allemand.

## Critères d'acceptation

- [x] Un collaborateur avec « approuver » publie un brouillon prêt en un clic ; il est aussitôt lisible en public.
- [x] Un collaborateur sans « approuver » ne peut pas publier (403) et ne voit pas le bouton.
- [x] Un brouillon sans PDF (ou un magazine sans couverture) n'est pas publiable (422).
- [x] Les routes soumettre, approuver et refuser n'existent plus ; reprendre ne vaut que pour un document dépublié.
- [x] Ni l'API publique ni l'admin ne renvoient `validateur_nom` ou `validateur_qualite`.
- [x] La migration remet les documents soumis en brouillon et garde les noms des validateurs.
- [x] La carte des clubs montre les trois choix avec leur nombre ; un clic filtre la liste.

## Hors périmètre

- Les autres circuits à deux personnes (quiz, articles de l'équipe, rapports) ne changent pas.
- Le contenu du livre officiel chargé par `livres_officiels.py` ne change pas.
