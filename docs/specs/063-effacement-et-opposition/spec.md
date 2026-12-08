# 063 — Effacement et opposition : supprimer son compte, sortir des classements publics

## Objectif

La loi n° 2019-014 (art. 39 et suivants) donne à chacun un droit d'effacement et d'opposition sur ses données
(`docs/PRD.md`, « Droits des personnes »). L'accès et la rectification existent (spec 017) ; l'effacement et
l'opposition manquent (`docs/SECURITY.md`). C'est un préalable à l'ouverture (phase 5).

Concerne les comptes d'élève, d'encadreur et de visiteur. Les collaborateurs se gèrent par la révocation (spec 015).

Décisions du porteur du projet (2026-12-02) :
- l'effacement se demande soi-même depuis son profil (mot de passe exigé, 30 jours pour changer d'avis), et l'équipe
  peut aussi effacer sur demande écrite (un parent pour un mineur, par exemple), avec un motif ;
- les données personnelles sont effacées, mais les contributions publiées (articles, commentaires, messages de
  forum, rapports) restent en ligne, signées « Ancien membre » ; le registre des points et le journal restent,
  rattachés à un compte effacé (ADR-0004, « rien ne se supprime »).

## Comportement attendu

**Demander l'effacement (élève, encadreur ou visiteur connecté)**
1. Dans mon profil, « Supprimer mon compte » m'explique ce qui sera effacé, ce qui restera signé « Ancien membre »,
   et le délai de 30 jours.
2. Je saisis mon mot de passe et je confirme. Je suis déconnecté de tous mes appareils.
3. Pendant 30 jours, si je me reconnecte, le site me dit « Ton compte sera effacé le JJ/MM » et me propose
   « Garder mon compte ». Si je le garde, tout redevient comme avant ; sinon je suis à nouveau déconnecté.
4. Pendant ces 30 jours, je ne compte plus dans les effectifs de mon club ni dans les classements publics, et mon
   profil n'apparaît plus nulle part en public. Mes contributions restent en ligne.
5. Le 30e jour, le compte est effacé (voir « Effacement » ci-dessous). Je ne peux plus me connecter.

**Effacer à la demande (collaborateur national avec « Inscrits : Modifier »)**
1. Sur la fiche d'un inscrit, « Effacer le compte » demande un motif (la demande reçue, sa date, qui l'a faite) et
   la double authentification.
2. L'effacement est immédiat, sans délai de 30 jours : la demande écrite tient lieu de confirmation. Il est
   journalisé avec le motif.
3. Une demande en cours (les 30 jours) peut être accélérée de la même façon.

**Effacement**
- Effacé : prénom, nom, e-mail, téléphone, fiche d'adhésion de l'élève (naissance, parents, responsable, réseaux…),
  fiche de l'encadreur (fonction précisée, discipline, commune), fiche du visiteur, sessions, codes de confirmation,
  double authentification, notifications. L'identifiant de connexion et le pseudonyme sont remplacés : ils
  redeviennent libres pour d'autres.
- Gardé, sans nom : les articles, commentaires, messages de forum, rapports et photos publiés, signés « Ancien
  membre » ; le registre des points ; le journal d'audit ; les décisions de modération ; les numéros de carte et de
  certificat (jamais réattribués), qui ne vérifient plus rien en public (« Ce document n'est plus valide »).
- Le club est recalculé (effectifs, activation) ; un président ne peut pas demander l'effacement avant d'avoir passé
  la présidence, comme pour quitter son club.

**Opposition : sortir des classements publics**
1. Dans mon profil, « Ne pas apparaître dans les classements publics » (élève ou encadreur).
2. Coché, mon pseudonyme (ou mon nom d'encadreur) disparaît du Hall of Fame et de toute liste publique classée ;
   mes points continuent de compter pour moi et pour mon club, et je vois toujours mon rang dans mon espace.
3. Décoché, je réapparais au prochain calcul.

## Critères d'acceptation

- [x] Étant donné un élève connecté, quand il demande l'effacement avec son bon mot de passe, alors sa demande est
      enregistrée avec une échéance à J+30, ses sessions sont coupées et la demande est journalisée.
- [x] Mauvais mot de passe : 403, rien n'est enregistré. Président du club : 409 avec le message de passation.
- [x] Pendant le délai, le compte ne figure ni dans les classements publics ni dans les effectifs de son club ;
      le club est recalculé à la demande et à l'annulation.
- [x] Étant donné une demande en cours, quand la personne se reconnecte et choisit « Garder mon compte », alors la
      demande est annulée, journalisée, et le compte redevient normal.
- [x] Étant donné une demande échue, quand la tâche quotidienne tourne, alors le compte est effacé : plus aucun
      champ personnel listé ci-dessus ne subsiste en base, l'identifiant et le pseudonyme sont libres, la connexion
      est refusée comme pour un compte inconnu. Relancer la tâche ne fait rien de plus.
- [x] Après effacement, les contributions publiées restent lisibles et sont signées « Ancien membre », sans club ;
      le registre des points garde ses lignes ; le journal garde ses entrées.
- [x] La vérification publique d'une carte ou d'un certificat d'un compte effacé répond « plus valide », sans nom
      ni pseudonyme.
- [x] Étant donné un collaborateur avec « Inscrits : Modifier » et la double authentification, quand il efface un
      compte avec un motif, alors l'effacement est immédiat et journalisé. Sans le droit, ou collaborateur de DRE
      (les inscrits se gèrent au niveau national) : 403 ; motif trop court : 422 ; compte de collaborateur : 422 ;
      compte déjà effacé : 409 ; président d'un club : 409.
- [x] Étant donné un élève qui coche l'opposition, alors il disparaît du Hall of Fame (DRE et national) mais garde
      son rang personnel et compte toujours pour son club.

## Cas limites et erreurs

- Demande deux fois : la seconde renvoie la demande en cours, sans repousser l'échéance.
- Encadreur dernier encadreur de son club : l'effacement est permis ; le club est recalculé comme à un départ.
- Encadreur dont la demande de vérification attend ou a été refusée : elle sort de la file de l'admin et de son
  compteur pendant les 30 jours et après l'effacement (elle ne se décide plus), et y revient à sa place s'il garde son
  compte.
- Élève suspendu par l'équipe : il ne peut pas se connecter, donc pas demander lui-même ; l'équipe peut effacer.
- Contenu en attente de modération au moment de l'effacement : il est retiré (jamais publié sans auteur connu).
  Si c'est la modification d'un contenu déjà publié, seule la modification est abandonnée : la version publiée
  reste en ligne, signée « Ancien membre ».
- Lauréat d'un semestre clos qui a fait opposition, ou qui supprime son compte : il garde sa place au palmarès,
  signé « Lauréat anonyme », sans club.
- Échec de l'effacement d'un compte par la tâche quotidienne : les autres comptes sont traités, la tâche sort en
  erreur et le compte est retenté le lendemain.
- Partie de quiz en cours : terminée sans points. Invitations aux événements à venir : retirées ; les présences
  passées restent, sans nom.
- Un parent qui écrit pour un élève : traité par l'équipe ; la spec ne vérifie pas l'identité du parent (procédure
  de l'équipe, hors du site).
- Sauvegardes : les données effacées disparaissent des sauvegardes à leur rotation ; la page de confidentialité le
  dit.

## Hors périmètre

- Export des données (portabilité) : non exigé par la loi togolaise, à une spec ultérieure si besoin.
- Effacement des contributions elles-mêmes : l'auteur les retire une à une depuis son espace avant l'effacement.
- Comptes collaborateurs et joueurs invités (déjà purgés à 7 jours, spec 031).
- Vérification de l'identité d'un demandeur extérieur.

## Questions ouvertes

- Opposition : limitée aux classements publics (hypothèse retenue le 2026-12-02, faute d'autre traitement
  facultatif : le site n'envoie que des e-mails nécessaires au compte). À confirmer avec le juriste.
- Le site n'a pas encore de page de confidentialité : à rédiger et à faire relire par le juriste (avec la spec
  058), avec l'effacement, son délai, ce qui reste et la rotation des sauvegardes.
