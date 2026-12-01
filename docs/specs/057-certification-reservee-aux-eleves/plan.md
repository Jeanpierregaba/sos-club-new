# 057 — Plan technique

## Approche

Une seule porte : `peut_certifier` ne dit oui qu'à un élève. `peut_jouer`, qui s'appuyait sur elle pour les encadreurs,
obtient sa propre règle. Le contrôle est refait dans la partie (lancement, reprise, réponse), pas seulement sur la route.
Les acquis sont traités par une migration de données, sur le modèle de la remise à zéro de la spec 049.

## Fichiers touchés

- `backend/app/quiz/dependances.py` : règle de l'encadreur pour les jeux, `peut_certifier`, message.
- `backend/app/quiz/partie.py` : refus au lancement, à la reprise et à la réponse.
- `backend/app/certification/{joueur,progression,gestion,suivi}.py` : acquis, badges, réémission, suivi.
- `backend/app/points/bareme.py` : action désactivée et hors service (la constante reste : elle sert à l'historique).
- `backend/alembic/versions/<rev>_certification_reservee_aux_eleves.py`.
- `src/routes/_connecte/certification.parcours.*`, `src/components/admin/SuiviCertification.tsx`, `messages/*.json`.
- `docs/PRD.md`, `docs/guide-encadreur.pdf` (déjà conforme à la règle), `docs/guide-super-administrateur.pdf`.

## Données

Migration de données, sans changement de schéma et sans suppression. Dans une transaction, sous verrou des tables
`certificat`, `mouvement_points` et `tentative_quiz` :

1. certificats `valide` d'un encadreur : `revoque`, motif, date ;
2. ligne opposée au gain (`annulation:<id>`), dans son semestre et son année, si elle n'existe pas déjà ;
3. notification `certification_revocation` ;
4. parties de certification en cours d'un encadreur : terminées, non réussies ;
5. barème : `encadreur.certification` inactive et hors service.

## API / interfaces

Aucune nouvelle route. `GET /certification` : 403 pour un encadreur, avec un message propre. Schémas inchangés.

## Dépendances

Aucune.

## Sécurité

Le droit se vérifie dans l'API, à chaque étape d'une partie. Le retrait de points passe par le journal.

## Tests

TDD sur les droits (un test par rôle) et sur la migration (certificat valide, déjà révoqué, sans gain, partie en cours,
second passage). Les tests existants qui certifient un encadreur sont réécrits, aucun n'est désactivé.

## Risques

- **Irréversible pour les personnes** : avant la production, compter les certificats d'encadreurs concernés et le dire à
  l'équipe ; les prévenir avant la révocation.
- Les vies sont communes : une partie oubliée « en cours » réserverait une vie, d'où l'étape 4.
