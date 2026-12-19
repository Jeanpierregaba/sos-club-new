# 077 — Plan technique

## Approche

On réutilise la vérification de la spec 018 : l'état `en_attente` ferme déjà tous les accès (`encadreurs_actifs`,
`encadreur_actif`, cartes, classements, forums, quiz), et la file filtre déjà sur l'établissement actuel, donc sur la
nouvelle DRE. Une seule donnée manque : l'établissement où l'encadrant avait été validé. Elle distingue une
revalidation d'une inscription et s'affiche à l'équipe.

Écarté : garder l'encadrant actif dans l'ancien club et ranger la demande dans une table à part. C'est plus lourd, et
contraire à la demande (« comme à son inscription »).

## Données

- Migration Alembic non destructive : `encadreur.etablissement_precedent_id`, UUID facultatif, clé étrangère vers
  `etablissement` (`RESTRICT`), avec un index. Aucune reprise : la colonne est vide pour les comptes existants.
- Remplie quand un encadrant **actif** change d'établissement ; gardée pendant l'attente et après un refus ; vidée à la
  validation.

## API

- `encadreurs/service.py`, `modifier_profil` : si l'état est `actif` et que l'établissement change, l'état passe à
  `en_attente`, `etablissement_precedent_id` prend l'ancien, `demande_le` est maintenant, `decide_le` et `decide_par`
  sont vidés. L'entrée du journal devient `encadreur_change_etablissement`, avec les mêmes détails « avant / après » ;
  les autres modifications gardent `profil_encadreur_modifie`.
- `clubs/affiliations.py`, `quitter_clubs` (ex `changer_etablissement_encadreur`) : clôt les rattachements dans tous
  les cas et ne rattache plus jamais.
- `encadreurs/verification.py` : `DemandeEncadreur.etablissement_precedent`. `activer` vide la colonne ; `activer` et
  `refuser` choisissent l'e-mail, créent la notification (revalidation seulement) et notent le changement au journal.
- `courriel/messages.py` : deux messages, changement validé et changement refusé.
- `EspaceEncadreur.etablissement_precedent` et `ProfilEncadreurAdmin.etablissement_precedent`.
- `comptes/oubli.py`, `eligible` : un encadrant en revalidation ou refusé après un changement garde la
  réinitialisation, car son adresse a déjà été validée.
- `referentiel/fusion.py` : `etablissement_precedent_id` suit l'établissement gardé.
- `comptes/effacement.py` : la colonne est vidée à l'effacement du compte.
- Types du site régénérés (`app.export_openapi`, `npm run api:types`).

## Site

- `components/espace/EspaceEncadreur.tsx` : avertissement et bouton du dialogue ; messages « en attente », « refusé »
  et « Et ensuite ? » propres au changement.
- `routes/_connecte/admin/encadrants.tsx` : étiquette, ancien et nouvel établissement, texte de confirmation sans les
  points de bienvenue.
- `routes/_connecte/admin/inscrits.$id.tsx` : ligne « Ancien établissement ».
- `lib/admin.ts` : libellé de la nouvelle action (sa catégorie, « Clubs », suit déjà son préfixe) ;
  `admin/inscrits.py` : l'action entre dans l'historique de la fiche.

## Dépendances

Aucune.

## Sécurité

La règle est appliquée dans l'API, dans la même transaction que le changement et sous le verrou du profil : aucun
instant où l'encadrant est actif dans le nouvel établissement. La case « Chaque requête vérifie le droit sur CETTE
ressource » de `docs/SECURITY.md` est complétée. Aucune donnée d'élève nouvelle n'est exposée ; la file montre un nom
d'établissement de plus aux seuls collaborateurs habilités.

## Tests

Droits : fonctionnalité critique, les tests de l'API sont écrits avant le code.

- API : un test par critère d'acceptation, plus les cas limites (établissement inactif, retour à l'ancien, deuxième
  changement, version périmée, fusion pendant l'attente). Les tests actuels qui attendent un rattachement immédiat sont
  mis à jour, car la règle change.
- Site : `EspaceEncadreur.test.tsx` (avertissement, messages) et la file de l'équipe ; libellé du journal.
- Vérification au navigateur avec les comptes de démonstration locaux.

## Risques

- **Clubs** : un départ fait baisser l'effectif dès la demande, avant la décision. Un club à 3 encadrants passe en
  régularisation (15 jours). C'est déjà le cas aujourd'hui pour un départ ; l'avertissement du dialogue limite les
  erreurs.
- **File plus longue** à la rentrée, quand les encadrants sont mutés : même file et mêmes droits que les inscriptions.
- **Retour arrière** : la migration se défait sans perte autre que l'ancien établissement affiché.

## Documentation

PRD (Q16 et glossaire « Rattachement »), note dans la spec 033, `docs/SECURITY.md`, `TASKS.md`.
