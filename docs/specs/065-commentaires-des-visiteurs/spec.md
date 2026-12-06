# 065 — Commentaires des visiteurs

## Objectif

Le PRD prévoit que le visiteur (parent, partenaire, grand public) puisse commenter (`docs/PRD.md`, profils), mais
seuls les élèves et les encadreurs vérifiés le peuvent aujourd'hui ; la ligne R19 de TASKS.md le signale.

Décision du porteur du projet (2026-12-02) : un visiteur au compte confirmé commente les articles, **sans points**,
avec les mêmes garde-fous que les autres (spec 062, ADR-0018), signé par son prénom, l'initiale de son nom et
« Visiteur ».

## Comportement attendu

1. Connecté avec mon compte visiteur confirmé, je vois le formulaire sous un article, comme un élève.
2. J'envoie mon commentaire : il paraît aussitôt, signé « Awa K. · Visiteur ». Les coordonnées sont refusées, le
   double envoi et la limite de 20 par jour s'appliquent, comme pour tous.
3. Aucun point ne m'est crédité (un visiteur n'en a pas) ; le rédacteur de l'article est prévenu comme pour les
   autres commentaires.
4. Je retrouve mes commentaires dans « Mes commentaires » et je peux les retirer.
5. L'équipe nationale peut retirer mon commentaire avec un motif ; je suis prévenu.

## Critères d'acceptation

- [ ] Étant donné un visiteur confirmé, quand il envoie un commentaire valide, alors l'API répond « publié » et le
      commentaire figure dans la liste publique avec la signature `{profil: "visiteur", nom: "Prénom I."}`, sans
      club ni fonction.
- [ ] Aucun mouvement de points n'est écrit pour un commentaire de visiteur ; le rédacteur de l'article reçoit sa
      notification.
- [ ] Les garde-fous de la spec 062 s'appliquent au visiteur (coordonnées 422, double envoi 200, 21e envoi du jour
      429).
- [ ] La signature ne montre jamais le nom complet ni l'e-mail du visiteur.
- [ ] « Mes commentaires » et le retrait par l'auteur fonctionnent pour un visiteur.
- [ ] Un collaborateur national avec « Modération : Supprimer » retire le commentaire d'un visiteur ; un
      collaborateur de DRE reçoit 404 (un visiteur n'appartient à aucune DRE).
- [ ] Sur le site, le formulaire s'affiche pour un visiteur, sans la case « Afficher mon club ».
- [ ] Un visiteur ne peut toujours pas rédiger d'article (403 inchangé).

## Cas limites et erreurs

- Visiteur dont l'e-mail n'est pas confirmé : il ne peut pas se connecter (spec 030), donc pas commenter.
- Visiteur suspendu par l'équipe : refusé comme les autres comptes suspendus.
- Prénom ou nom vide ou fait d'espaces : la signature tombe sur « Un visiteur ».
- `afficher_club` envoyé à vrai par un visiteur : ignoré.

## Hors périmètre

- Points, badges ou classement pour les visiteurs (exclus par le PRD).
- Rédaction d'articles ou participation aux forums par un visiteur.

## Questions ouvertes

Aucune.
