# 058 — Plan technique

## Approche

Un domaine `forums` porte les règles d'accès dans un seul module, `acces.py` : qui lit, qui écrit, qui anime. Chaque
route passe par lui. **Public** : le moteur de modération existant (ADR-0009), avec deux types, `forum` et
`message_forum`. **Privé** : des tables propres au domaine. Un message privé n'entre jamais dans `contenu` : une erreur
sur une route publique ne peut donc pas l'exposer.

## Fichiers touchés

- `backend/app/forums/` (créé) : `models`, `schemas`, `acces`, `service` (forums), `messages_prives`, `messages_publics`,
  `types` (moteur), `contact` (détection des coordonnées), `signalements`, `animation`, `administration`, `router`,
  `router_admin`.
- `backend/app/moderation/models.py` : contraintes étendues aux deux types. `backend/app/admin/catalogue.py` : module
  `forums`. `backend/app/points/bareme.py` : `encadreur.sujet_forum` en service.
- Site : `src/routes/forums.index.tsx` et `forums.$id.tsx` (publics, trois langues),
  `src/routes/_connecte/mes-forums.*`, `mon-club.forums.*`, `admin/forums.*`, `src/components/forums/`, menu, en-tête de
  l'espace, file de modération, `messages/*.json`.

## Données

- `forum` : club, créateur, visibilité, état, date de fin ; pour un privé, titre, axe et présentation ; pour un public,
  `contenu_id` unique. Contrainte : privé sans `contenu_id`, public avec. Un déclencheur ou l'absence de route interdit
  de changer la visibilité ; un test le vérifie.
- `forum_message` (privé) : forum, auteur, texte, réponse à, état (visible, masqué, retiré), motif, version.
- `forum_signalement` : message privé **ou** contenu public (l'un des deux), unique par personne et par message.
- `forum_exclusion` : forum, élève, par qui, motif, levée. `forum_epingle` : un message par forum.
- Migration additive, réversible tant qu'aucun forum n'existe ; sinon le retour arrière refuse.

## API / interfaces

- Public : `GET /forums`, `GET /forums/{id}`, `GET /forums/{id}/messages`.
- Encadreur : `POST|PUT /mes-forums`, soumettre, retirer, clore, rouvrir, épingler.
- Club : `GET /clubs/moi/forums`, `.../{id}`, `.../messages` (lire, écrire, retirer).
- Commun : `POST /forums/messages/{id}/signalement`. Animation : signalements, exclusions.
- Admin : liste, lecture journalisée d'un privé, signalements, retrait, clôture.
- Pagination par curseur ; pas de temps réel.

## Dépendances

Aucune.

## Sécurité

- 404, et non 403, pour un forum privé qu'on ne doit pas connaître. `Cache-Control: no-store` sur tout le privé.
- Les schémas destinés aux élèves, aux encadreurs et au public n'ont pas de champ « nom » pour un élève.
- Détection des coordonnées côté API, sur un texte normalisé (espaces, points, chiffres en toutes lettres exclus).
- `noindex` sur le privé ; aucune route publique ne lit `forum_message`.
- Droits `forums` sensibles (double authentification), périmètre de DRE, lecture journalisée.
- Suppression d'un compte : textes privés conservés sans auteur, selon la durée à décider.

## Tests

TDD sur `acces.py` (matrice rôle × club × visibilité × état), `contact.py`, la confidentialité des réponses (aucun nom),
les signalements et les points. Composants du site. Puis `/audit-securite` ciblé avant tout déploiement.

## Risques

- **Un message choquant lu avant son retrait** : risque accepté par l'ADR-0017 ; réduit par le masquage au signalement.
- **Faux positifs** de la détection (dates, scores) : liste de cas dans les tests.
- **Charge de modération** du public : plafonds de 3 messages en attente par auteur.
- **Harcèlement par pseudonyme** : l'équipe remonte au compte par le journal ; l'animateur agit sans connaître le nom.
