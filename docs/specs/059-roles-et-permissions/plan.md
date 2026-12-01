# 059 — Plan technique

## Approche

La table `permission` reste la seule source des droits effectifs : `dependances.py` et toutes les routes ne changent
pas. Un rôle devient une donnée ; enregistrer un rôle réécrit, dans la même transaction, les permissions de ceux qui le
suivent. Calculer les droits par jointure à chaque requête aurait touché le contrôle d'accès, pour le même effet.
ADR-0008 reçoit une note : les rôles ne sont plus de simples préréglages.

## Fichiers touchés

- Créés : `backend/app/admin/{roles,comptes_collaborateurs,super_admins,router_acces}.py`, une migration, les tests
  `test_roles.py`, `test_compte_collaborateur.py`, `test_super_admins.py`, `test_migration_roles.py`.
- Modifiés : `admin/{models,schemas,collaborateurs,catalogue,router}.py`, `comptes/oubli.py` si besoin,
  `courriel/messages.py`, `seed_commun.py`, `activite/chemins.json`, `openapi.json`.
- Site, créés : `admin/collaborateurs.roles.index.tsx`, `collaborateurs.roles.$id.tsx`, `src/routes/courriel.confirmer.tsx`,
  `src/components/admin/collaborateurs/` (onglets, formulaires, aperçu, dialogue avec code).
- Site, modifiés : `collaborateurs.index.tsx`, `collaborateurs.$id.tsx`, `MatriceDroits.tsx`, `lib/admin.ts` (libellés du
  journal), `lib/api/client.ts` et les fichiers générés.

## Données (migration non destructive)

- `role_collaborateur` : id, nom, `nom_normalise` unique, description, actif, version, dates.
- `permission_role` : rôle, module, action.
- `collaborateur` : `role_id` (nul : aucun), `sur_mesure`, `version`, `email_change_le`. `role_depart` est gardé, plus lu.
- `changement_email` : collaborateur, nouvelle adresse, empreinte du jeton, expiration, confirmé, annulé. Une seule
  demande ouverte par collaborateur.
- Les 7 rôles sont copiés en dur dans la migration, sans importer le catalogue. Le retour arrière garde les droits.

## API (toutes réservées au super-administrateur, sauf la confirmation)

- `GET|POST /admin/roles`, `GET|PUT /admin/roles/{id}`, `POST /admin/roles/{id}/{apercu,desactiver,reactiver}`.
- `PUT /admin/collaborateurs/{id}/permissions` : reçoit aussi `role_id` et `version`. Le serveur déduit `sur_mesure` en
  comparant la grille au rôle.
- `PUT /admin/collaborateurs/{id}/compte`, `POST …/email`, `POST …/email/annuler`, `POST …/super-admin`,
  `POST …/super-admin/retirer`.
- `POST /courriel/confirmation/info` et `POST /courriel/confirmation`, publics, jeton dans le corps.

## Dépendances

Aucune.

## Sécurité

- Ordre des verrous : rôle, super-administrateurs, collaborateurs par identifiant, compte. Le même partout.
- Code de l'auteur par `verifier_code` (anti-rejeu) avec la limite d'essais existante.
- L'e-mail est envoyé avant l'écriture, sans verrou ouvert, puis tout est relu sous verrou (comme la spec 055).
- Risque principal : un super-administrateur compromis qui détourne un compte en changeant l'e-mail puis en
  réinitialisant la double authentification. D'où le code exigé, l'ancienne adresse prévenue et les 24 heures d'attente.
- Jetons stockés en empreinte, `Referrer-Policy` et `noindex` sur la page de confirmation, rien dans le journal.

## Tests

TDD sur la propagation des droits, la migration, le dernier super-administrateur, la confirmation d'e-mail et les 403.
Concurrence : rôle modifié pendant qu'on le donne, deux retraits simultanés. Site : onglets, aperçu, sur mesure.

## Risques

- Un droit sensible ajouté à un rôle bloque ceux qui n'ont pas la double authentification jusqu'à son activation :
  l'aperçu les nomme.
- Beaucoup de collaborateurs en poste peuvent sortir « sur mesure » de la migration (par exemple les modérateurs
  d'avant les forums, spec 058) : leurs droits ne bougent pas, et il faut les réaligner un par un.
- Dans la base de test, les rôles viennent de la migration : le nettoyage entre tests doit les préserver.
