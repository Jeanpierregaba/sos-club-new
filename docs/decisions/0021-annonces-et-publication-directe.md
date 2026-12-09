# 0021 — Publication directe par le super administrateur et annonces en popup

- **Statut** : Accepté (spec 069), amendé le 2026-12-09 (spec 073)
- **Date** : 2026-12-08

## Contexte

Depuis la spec 028, une ressource de la bibliothèque est publiée à deux personnes : un collaborateur la prépare et
la soumet, puis un autre, qui n'y a pas contribué, la publie en nommant le validateur du contenu médical. L'équipe
nationale est petite. Quand personne d'autre n'est disponible, le super administrateur doit attendre pour publier un
document qu'il a lui-même préparé.

L'équipe veut aussi annoncer un événement ou une rencontre par une image qui s'ouvre en popup sur le site. Elle veut
la publier elle-même, sans relecture.

## Options envisagées

Pour la bibliothèque :

1. **Garder la règle à deux personnes pour tous** : c'est le plus sûr, mais le blocage décrit plus haut demeure.
2. **Laisser le super administrateur publier seul** (retenu) : un brouillon passe directement en ligne. Le validateur
   médical reste nommé et affiché, et la publication est journalisée.
3. **Laisser publier seul tout collaborateur qui a le droit d'approuver** : la règle à deux personnes n'aurait alors
   plus de sens.

Pour les annonces :

1. **Réutiliser l'agenda** : un événement a déjà une image, mais il a ses propres règles (décisions sur les
   événements des clubs, page de détail), et un popup n'est pas un événement.
2. **Un petit domaine à part** (retenu) : une table, une image, une période, un lien facultatif. Publication directe
   par les collaborateurs qui ont le droit « Annonces », sous double authentification.

## Décision

- **Bibliothèque** : une route `POST /admin/bibliotheque/{id}/publier`, réservée au super administrateur. Elle passe
  un brouillon prêt (PDF, et couverture pour un magazine) directement à l'état publié, avec le validateur nommé. Le
  super administrateur peut aussi approuver une ressource soumise à laquelle il a contribué. Pour les autres
  collaborateurs, la règle de la spec 028 ne change pas. Les autres modules publiés à deux personnes (quiz, articles
  de l'équipe) ne changent pas non plus.
- **Annonces** :
  - un domaine `annonces`, avec un module de droits « Annonces » (consulter, créer, modifier ; créer et modifier
    sous double authentification), réservé au niveau national et attribué par le super administrateur, aucun rôle
    ne le recevant d'office ;
  - l'annonce en cours se calcule à la lecture ; une seule s'affiche, celle qui a commencé le plus récemment ;
  - l'image est préparée comme les autres photos (WebP, sans métadonnées) et n'est servie au public que pendant la
    période de l'annonce ;
  - le popup s'affiche une fois par visite (stockage de session du navigateur), jamais dans l'admin.

## Conséquences

- Une ressource publiée par le super administrateur n'a pas eu de second regard. C'est un risque accepté : le
  validateur médical reste nommé, et la publication est inscrite au journal (`bibliotheque_publiee_directement`).
- Une annonce publiée par erreur est visible par tous les visiteurs jusqu'à son arrêt. Elle s'arrête en un clic
  (« Arrêter maintenant ») et disparaît aussitôt de l'API publique.
- Un nouveau type d'image publique, à suivre dans `docs/SECURITY.md`.

## Amendement du 2026-12-09 (spec 073)

Le porteur du projet retire la file de validation de la bibliothèque. Un collaborateur qui a le droit « Bibliothèque :
approuver » (sensible, double authentification) publie un brouillon prêt en un clic, y compris un document qu'il a
préparé ; l'option 3 écartée plus haut devient donc la règle. L'état « soumis » et le droit « soumettre »
disparaissent ; les documents en attente reviennent en brouillon. Aucun validateur n'est plus demandé ni affiché :
les noms déjà saisis restent en base, comme historique, et ne sortent plus de l'API. La publication est journalisée
(`bibliotheque_publiee`). Les quiz et les articles de l'équipe gardent leur règle à deux personnes.

Pour que la version précédente de l'API reste utilisable en cas de retour arrière du déploiement, chaque publication
écrit un validateur neutre (« Équipe nationale »), que l'API ne renvoie pas, et la contrainte « publiée complète » ne
change pas. Pendant un tel retour arrière, seule l'action « Soumettre » de l'ancienne version échoue.

Risque accepté : un document peut partir en ligne sans second regard. Il se dépublie en un clic, et seuls les
collaborateurs à qui le super administrateur a donné « approuver » peuvent publier.
