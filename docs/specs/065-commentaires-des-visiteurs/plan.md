# 065 — Plan technique

## Approche

Ouvrir le chemin des commentaires au rôle `visiteur` sans toucher à celui des articles : une dépendance
`Commentateur` (élève avec profil, encadreur vérifié, visiteur confirmé) remplace `Auteur` sur les seules routes
des commentaires. Le moteur de modération crédite déjà selon `actions_auteur` : sans entrée pour `Role.visiteur`,
aucun point n'est écrit. La signature gagne un profil `visiteur`. Le périmètre du retrait par l'équipe traite un
auteur sans DRE comme « national seulement ».

## Fichiers touchés

- `backend/app/commentaires/dependances.py` (nouveau) : `commentateur`, `Commentateur`.
- `backend/app/commentaires/router.py` : `commenter` utilise `Commentateur` ; « Mes commentaires » reste ouvert à
  tout compte connecté.
- `backend/app/articles/public.py` (`signature`) : branche `Role.visiteur` → `Signature(profil="visiteur",
  nom="Prénom I.")`, repli « Un visiteur ».
- `backend/app/commentaires/service.py` : `afficher_club` forcé à faux pour un visiteur ; vérifier que la DRE d'un
  auteur visiteur vaut `None` dans `retirer_par_l_equipe` (404 pour un collaborateur de DRE).
- `backend/app/moderation/types.py` : rien si `actions_auteur` sans visiteur suffit ; sinon garde explicite.
- `src/components/articles/Commentaires.tsx` : `peutCommenter` inclut `visiteur` ; pas de case du club.
- `src/lib/articles.ts` (`signer`) : « Prénom I. · Visiteur ».
- `src/routes/_connecte/mes-commentaires.tsx` : accessible au visiteur (vérifier la garde de route).
- `docs/PRD.md` (profils, R19), `TASKS.md` (R19 close), `docs/specs/062…` rien.

## Données

Aucune migration.

## API / interfaces

Inchangées ; la valeur `"visiteur"` s'ajoute à `Signature.profil` (texte libre côté schéma, documentée).

## Dépendances

Aucune.

## Sécurité

Pas de nom complet ni d'e-mail en public (`docs/RULES.md`) ; filtre des coordonnées et limites de la spec 062 ;
retrait par l'équipe et par l'auteur. Le visiteur étant souvent un adulte inconnu de l'équipe, la limite de
20 commentaires par jour et le refus des coordonnées sont les garde-fous principaux (ADR-0018) : à rappeler dans
l'ADR.

## Tests

pytest : envoi publié, signature, aucun point, notification du rédacteur, garde-fous, « Mes commentaires », retrait
par l'auteur et par l'équipe (national / DRE 404), article toujours refusé au visiteur. Vitest : formulaire pour un
visiteur sans case du club, `signer` pour un visiteur.

## Risques

Afflux de commentaires d'adultes inconnus : le retrait après coup et la limite par jour suffisent pour l'ouverture ;
une limite par IP pourra suivre si besoin.
