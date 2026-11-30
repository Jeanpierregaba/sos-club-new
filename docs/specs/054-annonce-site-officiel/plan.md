# 054 — Plan technique

## Approche

Étendre le domaine `maintenance` (table, cache, garde, page d'administration) plutôt qu'en créer un second. L'API
décide ; le site ne fait qu'afficher. `settings.environnement == "preprod"` conditionne tout.

## Données

Migration non destructive : `etat_site.annonce_active` (booléen, faux), `annonce_le`, `annonce_par_id`.

## API

- `GET /api/etat-site` : ajoute `site_officiel`, l'adresse quand l'annonce s'applique à celui qui demande, sinon nul.
- `GET` et `PUT /api/admin/annonce-site-officiel` : super-administrateur, 404 hors preprod, journal.
- `GET /api/admin/moi` : `annonce_active`, pour le bandeau.
- Garde : maintenance d'abord, puis annonce : 503 avec `X-Raison: site_officiel`.
- Exemptions propres à l'annonce : connexion (et code), déconnexion, `moi`, état du site, activation d'une invitation,
  mot de passe oublié.

## Fichiers touchés

- `backend/app/maintenance/*`, `backend/app/config.py` (`site_officiel`, par défaut `https://clubsante.org` : aucune
  variable à ajouter sur le VPS), liste des comptes de test dans `dependances.py` (un test la compare à celle du seed),
  une migration, `backend/tests/test_annonce.py`, `openapi.json` et types.
- `src/components/PageSiteOfficiel.tsx`, `src/routes/site-officiel.tsx`, `src/routes/__root.tsx`,
  `src/routes/_connecte/admin/maintenance.tsx`, bandeau, `src/lib/api/client.ts`, `src/lib/admin.ts`, messages.

## Sécurité

Droit vérifié dans l'API sur chaque route. Comptes de test comparés à la liste exacte ; adresse fixe, jamais lue dans
la requête (pas de redirection ouverte).

## Tests

API d'abord : environnement, droits, passages, exemptions, priorité de la maintenance. Site : page, carte et bandeau.

## Risques

Le même code part en prod avec `main`, inactif : le test « hors preprod » en est le garde-fou.
