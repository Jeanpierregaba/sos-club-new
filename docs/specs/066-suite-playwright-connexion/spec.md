# 066 — Suite Playwright des parcours de connexion

## Objectif

Les parcours de connexion (garde des pages connectées, en-tête, retour arrière, déconnexion) ne sont vérifiés qu'à
la main. `docs/TESTING.md` prévoit une suite Playwright versionnée avant l'ouverture. Une régression sur ces
parcours bloquerait tous les comptes : elle doit être vue avant le déploiement.

Décision du porteur du projet (2026-12-02) : la suite tourne en local et dans la CI, sur chaque push ; un échec
bloque le déploiement.

## Comportement attendu

Pour un développeur : `npm run e2e` démarre la base, l'API et le site, crée des comptes de test jetables et joue
les parcours dans Chromium, en taille téléphone (375 px) et ordinateur. Dans la CI : la même suite, après les
vérifications du site et de l'API.

Parcours couverts :
1. **Garde** : un visiteur non connecté qui ouvre `/mon-espace` (ou toute page connectée) arrive sur `/connexion`,
   puis, une fois connecté, revient sur la page demandée.
2. **Connexion de chaque profil** : élève, encadreur vérifié, visiteur confirmé, collaborateur (avec double
   authentification) ; chacun arrive sur son espace et l'en-tête montre son menu (et plus « Se connecter »).
3. **Erreurs** : mauvais mot de passe (message clair, pas de détail sur l'existence du compte), compte suspendu,
   encadreur non vérifié.
4. **Retour arrière** : après déconnexion, le bouton « Précédent » du navigateur ne réaffiche pas une page connectée
   avec des données ; après connexion, « Précédent » ne ramène pas sur un formulaire de connexion inutile.
5. **Déconnexion** : l'en-tête revient à « Se connecter », les pages connectées redirigent à nouveau.
6. **Admin** : un compte sans droit d'administration qui ouvre `/admin` est renvoyé ; un collaborateur sans double
   authentification validée ne voit pas les écrans protégés.

## Critères d'acceptation

- [ ] `npm run e2e` joue les 6 parcours en local, en 375 px et en ordinateur, et passe sur une base vierge.
- [ ] Les comptes de test sont créés par la suite elle-même, avec des mots de passe générés à chaque exécution ;
      aucun secret n'est versionné, aucune donnée de `seed_dev` n'est lue.
- [ ] La suite ne touche qu'une base dédiée (`sosclub_e2e`) ; elle refuse de démarrer si l'API pointe ailleurs.
- [ ] Dans la CI, un job `e2e` tourne après `site` et `api` ; un échec fait échouer le workflow, donc le
      déploiement (`deployer.yml` appelle la CI).
- [ ] En cas d'échec, la trace Playwright (captures, vidéo, réseau) est jointe au run comme artefact.
- [ ] La suite dure moins de 5 minutes dans la CI.

## Cas limites et erreurs

- API ou site lents à démarrer : attente bornée sur leur santé (`/health`), puis échec clair.
- Port déjà occupé en local (le 8000 l'est souvent) : ports dédiés configurables, sans tuer d'autre processus.
- Limites de connexion par IP (anti-force brute) : la suite reste sous la limite ou utilise une IP par compte de
  test ; elle ne désactive jamais la protection.

## Hors périmètre

- Les trois parcours métier du PRD (élève, encadreur, équipe) au-delà de la connexion : spec ultérieure, sur cette
  même base.
- Firefox et WebKit : Chromium seulement pour commencer (les téléphones visés sont Android).
- Tests visuels (comparaison de captures).

## Questions ouvertes

Aucune.
