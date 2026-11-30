# 054 — Annonce « Le site officiel est en ligne » (preprod)

## Objectif

Des utilisateurs continuent d'ouvrir la version bêta (preprod), qui a servi aux tests. L'équipe doit pouvoir les
envoyer vers le site officiel, tout en gardant elle-même la bêta pour ses essais. Prolonge la spec 047.

## Comportement attendu

- Sur la preprod seulement, la page « Mode maintenance » de l'administration montre une seconde option : « Annonce du
  site officiel », à activer ou désactiver par un super-administrateur, après confirmation.
- Active, chaque page de la bêta est remplacée par : « Le site officiel des Clubs Santé est en ligne sur
  clubsante.org », avec un bouton vers https://clubsante.org. En dessous, « Connexion de l'équipe ».
- Continuent à utiliser la bêta, une fois connectés : les collaborateurs de l'administration, quel que soit leur
  rôle, et les quatre comptes de test `preprod.admin`, `preprod.encadreur`, `preprod.eleve`, `preprod.president`.
- Un bandeau rappelle à l'équipe, dans l'administration, que l'annonce est active.
- Rien n'est supprimé : désactivée, la bêta redevient comme avant.

## Critères d'acceptation

- [x] Hors preprod, l'option n'apparaît pas et sa route répond 404, même à un super-administrateur ; une annonce
      marquée active en base n'y a aucun effet.
- [x] Sur la preprod, seul un super-administrateur la bascule ; chaque changement est au journal, une seule fois.
- [x] Active, un visiteur, un élève et un encadreur ordinaires voient la page, et l'API leur répond 503, sur toutes
      les routes sauf connexion, déconnexion et état du site.
- [x] Active, un collaborateur et chacun des quatre comptes de test utilisent la bêta normalement.
- [x] Un compte suspendu, ou un collaborateur à l'accès expiré, n'a pas ce passage.
- [x] Un collaborateur invité peut encore activer son compte, et choisir un nouveau mot de passe.
- [x] Le bouton mène à https://clubsante.org ; la page existe en français, anglais et allemand, lisible à 375 px.
- [x] Désactivée, tout le monde retrouve la bêta en 5 secondes au plus.

## Cas limites et erreurs

- **Maintenance et annonce actives** : la maintenance l'emporte, avec sa règle (super-administrateurs seuls).
- **Utilisateur déjà connecté à la bêta** : il voit l'annonce à sa prochaine page ; une page ouverte l'y conduit au
  premier appel refusé.
- **Vrai utilisateur qui passe par « Connexion de l'équipe »** : il se connecte, puis revoit l'annonce.
- **Identifiant ressemblant (`preprod.autre`)** : aucun passage, la liste est exacte.
- **État illisible en base** : fermé, comme pour la maintenance.
- **Moteurs de recherche** : la page est en `noindex`.

## Hors périmètre

- Reprendre sur le site officiel les comptes, points ou clubs créés sur la bêta : il faut s'y inscrire à nouveau.
- Redirection automatique, texte ou adresse modifiables depuis l'administration.

## Questions ouvertes

Aucune. Page choisie le 2026-11-30, accès gardé à l'équipe et aux comptes de test.
