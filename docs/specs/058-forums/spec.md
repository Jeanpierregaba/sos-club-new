# 058 — Forums créés et animés par les encadreurs

**Statut : validée le 2026-12-01, avec les cinq ajustements de la relecture critique. Dépend de
l'[ADR-0017](../../decisions/0017-echanges-dans-les-forums.md).**

Sources : demande du 2026-12-01 ; R18 ; Q26 ; cahier des charges encadreur, § 5, 12, 13 et 18 ; ADR-0009.

Décisions du porteur du projet (2026-12-01) :

- les encadreurs créent et animent les forums ; un forum est **public** ou **privé** ;
- **privé** : réservé aux membres du club et aux administrateurs, sans validation préalable des messages ;
- **public** : lu par tous ; y écrivent les élèves confirmés et les encadreurs vérifiés, quel que soit leur club ; chaque
  message est validé par l'équipe avant de paraître ;
- seul gain : **+30** à l'encadreur quand son forum public est validé, pour **2 forums récompensés par mois** au plus.
  Rien pour un forum privé ni pour un message.

## Objectif

Donner aux encadreurs un lieu pour lancer une discussion sur un des 7 axes, répondre aux élèves et animer leur club,
sans messagerie privée et sans exposer l'identité d'un élève.

## Comportement attendu

### 1. Créer un forum (encadreur)

1. Dans **Mes forums**, l'encadreur vérifié d'un club en service choisit public ou privé, un titre (5 à 120 caractères),
   un axe et une présentation (20 à 2 000 caractères).
2. **Privé** : le forum ouvre aussitôt ; les membres confirmés et les autres encadreurs du club sont prévenus.
3. **Public** : il suit brouillon, en attente, à corriger, refusé ou publié, comme un article. L'équipe décide. À la
   première publication, l'auteur gagne +30 (deux fois par mois au plus) et les membres de son club sont prévenus.
4. La visibilité se choisit à la création et ne change plus. Au plus 10 forums privés ouverts par club et 3 forums
   publics en attente par encadreur.

### 2. Animer

1. Tous les encadreurs actifs du club animent les forums du club, avec les mêmes droits (règle de Mon Club Santé) :
   répondre, clore et rouvrir le forum, exclure ou réadmettre un élève, traiter les signalements.
2. **Privé** : ils retirent un message, avec un motif **choisi dans une liste** et lu par son auteur (un texte libre
   serait un message individuel d'adulte à mineur). **Public** : ils signalent à l'équipe ; seule
   l'équipe retire.
3. Un encadreur qui quitte le club perd ces droits aussitôt ; ses messages restent.
4. L'animateur voit le nombre de participants, de messages et de signalements. Aucun nom d'élève, jamais.

### 3. Participer

1. **Privé** : les membres confirmés, les encadreurs et le président lisent et écrivent, depuis **Mon club > Forums**.
   Pour toute autre personne, le forum n'existe pas (404).
2. **Public** : tout le monde lit `/forums`. Un élève confirmé ou un encadreur vérifié écrit ; son message attend
   l'équipe, et lui seul le voit d'ici là.
3. Un message : texte seul, 1 à 1 000 caractères, sans photo, sans lien, sans pièce jointe. Il peut répondre à un autre
   message, sur un seul niveau.
4. Signature : élève = pseudonyme (et son club s'il le choisit, en public) ; encadreur = prénom, initiale et fonction.
5. L'auteur retire son message, sans le modifier. En privé, les autres voient « Message retiré par son
   auteur » ; en public, il disparaît.
6. On est prévenu d'une réponse à son message, d'une décision sur son message et de l'ouverture d'un forum de son club.

### 4. Protéger

1. Un message contenant un numéro de téléphone, une adresse e-mail, un lien ou un identifiant de réseau social est
   refusé à l'envoi, avec une explication.
2. **Signaler** : tout lecteur connecté qui peut écrire signale un message, avec un motif. En privé, un message d'élève
   signalé est **masqué aussitôt** jusqu'à la décision ; les encadreurs du club et l'équipe en décident. Un message
   d'encadreur signalé est masqué de la même façon, et l'équipe seule en décide. Un message **rétabli** n'est plus masqué
   par un nouveau signalement : personne ne peut censurer les autres en signalant.
3. Chaque forum rappelle en tête : pas de noms ni de coordonnées, pas de diagnostic, et vers qui se tourner en cas
   d'urgence.
4. Un compte restreint ou suspendu, un élève exclu du forum ou retiré du club n'écrit plus.

### 5. Équipe nationale

1. La file de modération reçoit les forums publics et leurs messages, et un onglet **Signalements**.
2. Nouveau module de droits **Forums** (consulter, modérer), soumis à la double authentification, dans le périmètre de la
   DRE. Il permet de lire les forums privés ; chaque ouverture d'un forum privé est inscrite au journal.
3. L'équipe retire un message, clôt un forum, exclut un élève, avec un motif.

### 6. Cycle de vie

- **Ouvert**, **clos** (lecture seule, par un animateur ou l'équipe), **retiré** (par l'équipe).
- Un club suspendu, ou sans encadreur actif, met ses forums en lecture seule. Ils rouvrent avec lui.

## Critères d'acceptation

**Accès**

- [x] Seul un encadreur vérifié d'un club en service crée un forum ; élève, président, visiteur et encadreur en attente
      reçoivent 403, même par l'API.
- [x] Un forum privé, ses messages et son existence sont invisibles (404) pour un visiteur, un élève non confirmé, un
      élève ou un encadreur d'un autre club et un collaborateur sans le droit « Forums ».
- [x] Un membre retiré, ou un encadreur dont le rattachement a pris fin, perd l'accès à la requête suivante.
- [x] Aucun forum privé n'apparaît dans une recherche, une liste publique, un plan du site ou une notification adressée
      hors du club.
- [x] La visibilité d'un forum ne peut pas changer, même par l'API.

**Messages**

- [x] Public : un message non approuvé n'est visible que de son auteur et de l'équipe ; un auteur ne décide jamais du sien.
- [x] Privé : un message paraît aussitôt pour le club, et jamais ailleurs.
- [x] Un message avec un numéro, un e-mail, un lien ou un identifiant de réseau est refusé, y compris écrit avec des
      espaces ou des points ; un nombre ordinaire (« 120 élèves », une date) passe.
- [x] Le HTML et le Markdown d'un message s'affichent tels quels, sans être interprétés.
- [x] Un double envoi ne crée qu'un message ; au-delà de 20 messages publics ou 100 privés par jour, refus 429.

**Protection**

- [x] Aucune réponse de l'API destinée à un élève, un encadreur ou au public ne contient le nom d'un élève.
- [x] Un message signalé en privé, d'élève ou d'encadreur, est masqué aussitôt ; il est rétabli ou retiré une seule fois,
      et un message rétabli n'est plus masqué par un nouveau signalement.
- [x] Un message public ne peut pas être approuvé si son forum a été clos ou retiré entre-temps.
- [x] Un encadreur ne traite pas un signalement qui vise son message ou celui d'un collègue.
- [x] Un élève exclu lit encore le forum et ne peut plus y écrire ni y signaler.
- [x] Ouvrir un forum privé depuis l'admin écrit une ligne au journal, sans le texte des messages.

**Points et cycle**

- [x] +30 une seule fois par forum public, à sa première approbation, même après un retrait puis une nouvelle approbation,
      et 2 forums récompensés au plus par encadreur et par mois.
      Aucun point pour un forum privé ni pour un message.
- [x] Un forum clos, ou d'un club suspendu ou sans encadreur actif, refuse tout nouveau message.
- [x] Les écrans tiennent à 375 px et s'utilisent au clavier.

## Cas limites et erreurs

- **Retrait pendant une réponse** : la réponse est refusée, « Ce message n'est plus disponible ».
- **Deux animateurs décident en même temps** : le second reçoit 409.
- **Signalements répétés** : un seul par personne et par message, 10 par jour ; un abus se règle par l'exclusion.
- **Auteur supprimé ou suspendu** : ses messages privés restent, signés « Compte fermé ».
- **Élève qui change d'établissement** : il perd l'ancien forum ; ses messages y restent sous son pseudonyme.
- **Fusion d'établissements** : les forums suivent le club conservé.
- **Service indisponible** : le texte saisi n'est pas perdu.

## Hors périmètre

- Épinglage d'un message et date de fin d'un forum (version 2).
- Messages individuels, photos, pièces jointes, réactions, votes, temps réel, e-mails.
- Invitations de co-animateurs à accepter (CDC § 18) : tous les encadreurs du club animent déjà.
- +50 « discussion animée » et +10 « réponse utile » : critères et plafonds à définir.
- Forums créés par l'équipe, commentaires des visiteurs, chatbot.

## Questions ouvertes

Non bloquantes pour le code, **bloquantes pour la production** :

- Avis du juriste sur les échanges privés non prémodérés entre mineurs et sur l'information des parents (Q8, Q9).
- Durée de conservation d'un message retiré ou d'un forum clos. Proposition : 12 mois, puis effacement du texte.
- Vers qui orienter en cas d'urgence : numéro et texte à fournir par l'équipe.
