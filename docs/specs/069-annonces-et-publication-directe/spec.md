# 069 — Publication directe de la bibliothèque et annonces en popup

## Objectif

Deux besoins de l'équipe nationale :

1. **Bibliothèque** : publier une ressource oblige aujourd'hui à la soumettre, puis à attendre qu'un autre membre de
   l'équipe la publie. Cette règle à deux personnes date de la spec 028. Le super administrateur doit pouvoir publier
   lui-même, sans attendre un autre collaborateur. Le nom et la qualité de la personne qui a validé le contenu
   médical restent obligatoires et affichés au public. Pour les autres collaborateurs, rien ne change.
2. **Annonces** : l'équipe veut annoncer un événement ou une rencontre (finale du championnat, campagne, journée
   nationale) par une image qui s'ouvre en popup sur le site. Un nouveau module de l'admin, « Annonces », permet de
   téléverser l'image et de programmer sa période d'affichage.

## Comportement attendu

### A. Publication directe par le super administrateur

1. Sur la fiche d'une ressource en **brouillon**, le super administrateur voit un bouton « Publier directement ». Le
   bouton apparaît dès que le PDF est déposé (et la couverture, pour un magazine). Ce sont les conditions de la
   soumission, qui ne changent pas.
2. Le bouton ouvre la même fenêtre que l'approbation : nom et qualité du validateur, tous deux obligatoires. À la
   confirmation, la ressource est en ligne aussitôt, sans passer par « Soumise ».
3. Sur une ressource **soumise**, le super administrateur peut l'approuver même s'il a contribué à la préparer. Le
   bouton « Publier » n'est plus grisé pour lui.
4. L'action est inscrite au journal d'activité : « publiée directement », avec le validateur. Si quelqu'un d'autre
   avait soumis la ressource, il est prévenu comme pour une approbation.
5. Un collaborateur qui n'est pas super administrateur garde le parcours actuel. Il ne voit pas « Publier
   directement » et ne peut pas approuver une ressource à laquelle il a contribué.

### B. Annonces en popup

1. Un module « Annonces » apparaît dans le menu de l'admin pour les collaborateurs **du niveau national** qui ont le
   droit « Annonces : consulter » : une annonce s'affiche sur tout le site, une DRE n'y a pas accès. Aucun rôle ne
   reçoit ce module d'office ; le super administrateur l'attribue. La liste montre chaque annonce : vignette, titre, période, état (programmée, en cours, terminée) et
   lien éventuel.
2. **Créer** (droit « Annonces : créer ») : titre (pour l'équipe, jamais affiché au public), image (JPEG, PNG ou WebP,
   8 Mo au plus), texte alternatif obligatoire (ce qu'annonce l'image, lu par les lecteurs d'écran), lien facultatif
   (une page du site comme `/agenda/…`, ou une adresse `https://`), date et heure de début, date et heure de fin.
   L'annonce est publiée dès sa date de début, sans relecture par un autre collaborateur.
3. **Modifier** (droit « Annonces : modifier ») : changer les champs, remplacer l'image, ou supprimer l'annonce. Pour
   arrêter une annonce en cours sans la supprimer, « Arrêter maintenant » (avec confirmation) met sa fin à l'instant
   présent. Une annonce programmée ne s'arrête pas : on change ses dates ou on la supprime.
4. **Côté site** : quand une annonce est en cours, le visiteur la voit en popup peu après l'ouverture d'une page. Cela
   vaut pour les pages publiques en français, anglais et allemand, et pour les espaces élève et encadrant. Le popup
   n'apparaît jamais dans l'admin, ni sur les pages de connexion, d'inscription, d'activation, de mot de passe,
   de confirmation de l'adresse, de maintenance et du site officiel.
5. Le popup montre l'image en entier, adaptée à l'écran, avec un bouton « Fermer » et, s'il y a un lien, un bouton
   « En savoir plus ». « Échap » et un clic hors de l'image ferment aussi le popup.
6. **Une fois par visite** : une fois fermé, le popup ne revient pas pendant la visite, même si le visiteur change de
   page. Il revient à la visite suivante (nouvel onglet ou navigateur rouvert), tant que l'annonce est en cours. Si
   l'équipe remplace l'image ou change le lien, l'annonce compte comme nouvelle et revient dans la même visite.
7. **Une seule à la fois** : si plusieurs périodes se chevauchent, seule l'annonce qui a commencé le plus récemment
   s'affiche.
8. Chaque création, modification, remplacement d'image et suppression est inscrit au journal d'activité.

## Critères d'acceptation

### A. Bibliothèque

- [ ] Étant donné une ressource en brouillon avec son PDF, quand le super administrateur la publie directement avec
      un validateur, alors elle est publiée, visible dans la bibliothèque publique avec ce validateur, et le journal
      contient « bibliotheque_publiee_directement ».
- [ ] La publication directe sans PDF, ou d'un magazine sans couverture, est refusée (422) avec les messages de la
      soumission. Sans validateur, elle est refusée (422).
- [ ] La publication directe d'une ressource qui n'est pas en brouillon est refusée (409).
- [ ] Un collaborateur qui a tous les droits « Bibliothèque » sans être super administrateur reçoit un refus (403)
      sur la publication directe.
- [ ] Le super administrateur qui a contribué à une ressource soumise peut l'approuver. Un autre collaborateur qui y a
      contribué reçoit toujours le refus (403) actuel.
- [ ] Dans l'admin, « Publier directement » n'apparaît que pour le super administrateur, sur un brouillon.

### B. Annonces

- [ ] Un collaborateur qui a « Annonces : créer » crée une annonce avec image, texte alternatif et période. L'image
      est ré-encodée en WebP sans métadonnées, et la création est journalisée.
- [ ] Sans le droit, la liste, la création, la modification et la suppression sont refusées (403).
- [ ] L'API publique renvoie l'annonce en cours, avec son image, son texte alternatif, son lien et une version, ou
      rien s'il n'y en a pas. Une annonce programmée ou terminée n'est jamais renvoyée, et son image n'est pas servie
      au public (404).
- [ ] Si deux annonces se chevauchent, l'API publique renvoie celle dont le début est le plus récent.
- [ ] « Arrêter maintenant » retire aussitôt l'annonce de l'API publique.
- [ ] Une fin antérieure ou égale au début, un lien qui ne commence ni par `/` ni par `https://`, un texte
      alternatif vide ou une image invalide sont refusés (422).
- [ ] Remplacer l'image ou changer le lien change la version de l'annonce.
- [ ] Sur le site, le popup s'affiche sur une page publique et dans un espace connecté, et jamais dans l'admin.
      Fermé, il ne revient pas en changeant de page dans le même onglet, et revient si sa version change.
- [ ] Le popup est accessible : focus piégé dans la fenêtre, fermeture au clavier, image décrite par son texte
      alternatif, lien externe ouvert dans un nouvel onglet.

## Cas limites et erreurs

- **Super administrateur retiré** entre l'affichage et le clic : la publication directe est refusée (403) et rien
  ne change.
- **Deux clics simultanés** (publication directe et approbation) : la ressource est verrouillée, le second reçoit
  409 « Cette ressource n'est plus en brouillon » ou « n'est plus en attente de publication ».
- **Aucune annonce en cours** : l'API publique répond sans annonce, et le site n'affiche rien.
- **Image d'annonce introuvable dans le stockage**, ou stockage indisponible : le site n'affiche pas de popup, sans
  erreur visible pour le visiteur. Côté admin, l'erreur 503 habituelle s'affiche.
- **Annonce modifiée pendant qu'un autre collaborateur l'édite** : la version envoyée ne correspond plus, refus (409)
  « Cette annonce a changé depuis que tu l'as ouverte : recharge la page. »
- **Annonce supprimée** : son image est effacée du stockage, l'API publique ne la renvoie plus, et un visiteur qui
  avait déjà ouvert le popup peut le fermer normalement.
- **Mode maintenance ou redirection vers le site officiel** : le site ne charge pas, donc pas de popup.
- **Navigateur qui refuse le stockage de session** (navigation privée stricte) : le popup s'affiche une fois par
  chargement complet de page, sans erreur.
- **Fuseau horaire** : les dates sont saisies et affichées à l'heure de Lomé (UTC), et stockées en UTC.
- **Image très haute ou très large** : affichée en entier, sans la déformer, dans 90 % de la hauteur et de la largeur
  de l'écran.

## Hors périmètre

- La publication directe ailleurs que dans la bibliothèque : quiz, articles de l'équipe, agenda.
- Plusieurs annonces enchaînées dans un même popup, ou un carrousel.
- Une image différente selon la langue. La même image s'affiche en français, en anglais et en allemand.
- Un texte saisi dans le popup en plus de l'image. Tout le message est dans l'image.
- Des statistiques de vues ou de clics sur l'annonce.
- Un ciblage par DRE, par profil ou par club.

## Questions ouvertes

Aucune. Tranché le 2026-12-08 :

- le validateur médical reste obligatoire en publication directe ;
- le popup s'affiche sur le site public et dans les espaces connectés ;
- il s'affiche une fois par visite ;
- une seule annonce à la fois, programmée par dates.

À la relecture (2026-12-08) : le module « Annonces » est réservé au niveau national, comme les articles de l'équipe,
et « Arrêter maintenant » ne vaut que pour une annonce en cours.
