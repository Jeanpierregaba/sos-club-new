# SESSION-LOG

<!--
Une entrée par session de travail, la plus récente EN HAUT. Rempli par /fin-de-session.
Objectif : que la session suivante reparte avec le contexte, sans deviner.
Reste bref : les décisions vont dans un ADR (docs/decisions/), on se contente d'y faire un lien.

Format :

### AAAA-MM-JJ — titre court
- Fait :
- Pièges rencontrés :
- Décisions : (liens vers les ADR)
- Prochaine étape :
-->

### 2026-12-22 — Gestion du classement et validations (spec 079)

- Fait : spec 079 implémentée en trois lots sur `develop` (rien de poussé). Une place au classement se garde tant
  qu'un super-administrateur n'a pas validé la sortie ; les baisses de points attendent une validation ; l'écriture
  des points est réservée au super-administrateur ; la case d'opposition est supprimée et tous les masqués sont
  réaffichés. Les suppressions de compte, les retraits d'affiliation et les changements d'établissement passent par
  une demande (droits « suppressions » et « retraits »). Module « Classement » (trois onglets, filtres multiples dans
  l'adresse, gestes motivés, lots de 50, alerte avant le gel), écran des demandes, espaces du membre et de
  l'encadrant. Migrations `cbc32ab4fe98` et `f517940c38b2` (index).
- Pièges rencontrés : sur 50 000 élèves, la jointure des clubs aux places faisait estimer 636 millions de lignes à
  PostgreSQL, d'où une compilation JIT (1,7 s) : sommer les points par club d'abord ramène à 27 ms. La page et le
  total se lisent en une requête (`count(*) over ()`). `dict(result)` échoue en SQLAlchemy 2.1 : passer par `.all()`.
- Décisions : [ADR-0024](decisions/0024-une-place-gardee-au-classement-et-des-departs-valides.md).
- Prochaine étape : relecture finale ; avant le déploiement, prévenir les collaborateurs qui perdent l'écriture des
  points, attribuer les droits « suppressions » et « retraits », et lancer les migrations. Le module de gestion
  reste à 0,7–1,1 s sur 50 000 élèves.

### 2026-11-14 — Fermeture des specs 033 à 035 et spec R13

- Fait : comptes de préproduction créés par le seed dédié (`preprod.admin`, `preprod.encadreur`,
  `preprod.eleve`, `preprod.president`, club « Club Santé Préprod » actif), refusé hors `ENVIRONNEMENT=preprod`,
  mots de passe dans un fichier 600 sur le VPS. Vérification des e-mails d'inscription : le visiteur reçoit un code
  à 6 chiffres, l'élève aucun e-mail, l'encadreur seulement à l'activation ou au refus par l'équipe. Specs 033,
  034 et 035 relues et closes (tâches 15 et 7 cochées), commit groupé car leurs changements sont imbriqués.
  Spec 036 (R13) écrite avec son plan et ses tâches, en attente de validation.
- Pièges rencontrés : la suite API complète prend 28 min (chaque test tronque une vingtaine de tables) ; le seed de
  préprod change les mots de passe et coupe les sessions ; `.claude/launch.json` est une modification locale à
  laisser hors des commits ; la migration `4b93d2491b34` échoue sur une DRE inconnue, à tester sur une copie de la
  base de préprod avant `main`.
- Décisions : classements publics limités à la DRE et au national, classement interne d'un club privé ; page
  `/hall-of-fame` et entrée « Classements » ; corrections motivées, journalisées, nationales et à double
  authentification, sans part de club ; R14 garde le gel, les ex æquo et le Top 3. ADR-0013 à écrire avec
  l'implémentation.
- Prochaine étape : valider le plan de la spec 036 puis l'implémenter ; clore la spec 030 (tâche 17) et rédiger la
  spec 031.

### 2026-11-09 — Certification Génie Imhotep (spec 029)

- Fait : spec 029 livrée (R11). Un quiz porte un parcours (jeux ou certification) ; la certification a 12 places
  jouées dans l'ordre (403 sinon), une place publiée unique (index partiel), des paramètres et des règles de badges
  versionnés. Domaine `certification` : places réussies matérialisées, badges et certificat délivrés par insertions
  idempotentes (+500 par badge pour l'élève, +1 000 au certificat, `encadreur.certification` mis en service), club
  bénéficiaire enregistré pour R13, notifications. Certificat : numéro `GI-XXXX-XXXX-XXXX` (60 bits), PDF reportlab
  5.1 avec Noto Sans et QR code au seul titulaire, vérification publique `/certificats/<numéro>` sans nom complet,
  club au choix de l'élève. Équipe : `/admin/certification` (règles, certificats, révocation qui retire les points
  par `points.annuler`, réémission). Site : « Ma certification », partie d'une place, page publique, admin. Seed :
  12 quiz « [Test] » et un fascicule. API 1272 tests avant la relecture (suite complète), 168 ciblés après ; site 140.
  Relecture `reviewer` corrigée : place sautée en déplaçant un quiz pendant une partie, lettres éwé et kabiyè
  absentes d'Helvetica, club montré sans consentement (RULES), liste non bornée, fascicule dépublié invisible.
- Pièges rencontrés : `/admin/quiz/{quiz_id}` captait les chemins de gestion : préfixe `/admin/certification`.
  Un verrou du compte dans la progression pouvait s'interbloquer avec un lancement : remplacé par des insertions
  `ON CONFLICT DO NOTHING` dans un ordre fixe.
- Décisions : paliers du site réglables (Q24 provisoire), parcours dans l'ordre, élèves et encadreurs, nom réel dans
  le seul PDF, club public au choix de l'élève, police Noto Sans embarquée.
- Prochaine étape : pousser develop (migrations `19d3fa3f1a3d` et `d6ac6782bcd5`), puis R12.

### 2026-11-09 — Bibliothèque (spec 028)

- Fait : spec 027 commitée après la relecture (API 1024 tests). Spec 028 livrée (R10) : domaine
  `bibliotheque`, droits `bibliotheque` (approuver et dépublier sous 2FA, préparation préréglée pour les
  gestionnaires pédagogique et de contenus), publication à deux personnes avec validateur nommé, PDF de 20 Mo au
  plus contrôlé par pypdf 6.21 puis réécrit, couverture en WebP, lecture en flux par morceaux de 256 Ko,
  `no-store`, compteur agrégé, « À la Une » des 3 derniers magazines, page `/bibliotheque` sur les vraies
  données, espace admin (liste, fiche, dépôt avec progression). Proxy à 25MB. API 1160 tests avant la relecture,
  site 128.
  Relecture `reviewer` corrigée : fichier joint par annotation, actions GoToR/GoToE/multimédia, liens hors
  http(s)/mailto, PDF stocké = PDF réécrit et revérifié, focus du dépôt, `Object.hasOwn` pour les catégories,
  pluriels, carrousel sans arrêt de tabulation, flux refermé si le comptage échoue, tests de course.
- Pièges rencontrés : Docker s'arrête au redémarrage de la machine (1022 erreurs d'une suite sans base) :
  `open -a Docker` puis `docker compose up -d --wait`. pypdf 7.0.0 sortait juste (3 jours) : borné à `<7`.
  `exactOptionalPropertyTypes` : construire les paramètres d'URL sans clé `undefined`.
- Décisions : spec 028 (bibliothèque publique, publication à deux, PDF et couverture, compteur agrégé) ;
  `publie_le` suit la dernière publication.
- Prochaine étape : pousser develop (migrations `quiz` et `bibliotheque`, Caddy à 25MB), puis R11 (certification
  Génie Imhotep).

### 2026-11-08 — Quiz chronométrés et banque de quiz (spec 027)

- Fait : spec 027 livrée (R9). Partie arbitrée par le serveur (ADR-0004) : questions tirées au lancement dans
  une réserve, envoyées une à une avec leur heure d'envoi, réponse comptée dans 5 s + 2 s de tolérance, score seul
  à la fin, +50 à la première réussite d'un élève actif, plafond de 10 parties par quiz et par jour, clôture
  après 10 minutes d'inactivité. Banque de l'espace admin : brouillon, soumission, publication par un autre
  collaborateur qui nomme le validateur médical, refus, dépublication, paramètres versionnés, mode test effacé
  à sa fin. Site : `/quiz`, `/quiz/$id` (reprise d'une partie), banque, éditeur, paramètres.
  Relecture `reviewer` corrigée : question tirée remplacée par une copie au lieu d'être réécrite, reprise de
  partie et clôture des parties abandonnées à la lecture de la liste, verrou du joueur en FOR NO KEY UPDATE
  (interblocage avec le crédit de points), paramètres réservés à qui publie (2FA), verrou des quiz pendant un
  changement de paramètres, purge des essais oubliés, accessibilité et double clic de la partie.
- Pièges rencontrés : une fixture importée d'un module d'aide déclenche F811 : en faire une fonction et définir
  la fixture dans chaque fichier. `Result.tuples()` est déprécié (avertissement traité en erreur).
- Décisions : spec 027 (publication à deux personnes, joueurs connectés seulement, tirage dans une réserve, score
  seul à la fin).
- Prochaine étape : pousser develop (migration `quiz`), puis R10 (ressources et fascicules).

### 2026-11-08 — Photos (spec 024), commentaires (spec 025) et espace du président (spec 026)

- Fait : spec 024 livrée (photos stockées sur le disque du VPS derrière l'interface `Stockage` de l'ADR-0010,
  attestation de l'auteur pour chaque photo, recompression en WebP sans métadonnées, couverture et galerie,
  5 photos de 8 Mo au plus, effacement 90 jours après un refus, volume inclus dans la sauvegarde). Relecture
  `reviewer` corrigée : images MPO, EXIF malformés, limite de pixels explicite, disque indisponible → 503,
  couverture réattribuée, photos d'une version soumise gardées, cache public limité aux photos publiques.
  API 815 tests, site 105 ; après la spec 025 : API 868, site 112. Spec 025 (commentaires, R7) rédigée et planifiée.
- Pièges rencontrés : ne jamais lancer deux suites pytest ni modifier une migration pendant une suite (la base de
  test est recréée et deux tests rejouent Alembic). Pillow ne refuse qu'au double de `MAX_IMAGE_PIXELS` : la
  limite est vérifiée à la main.
- Décisions : spec 025 (élèves et encadreurs, liste à plat, 5 rémunérés puis 20 envois par jour, auteur de
  l'article notifié).
- Spec 025 livrée (commentaires, R7) : deuxième type du moteur de modération (`parent_id`, état `retire`,
  réglages par type `adresse`, `correction`, `points_permis`, `a_la_publication`, attente comptée par type),
  domaine `commentaires`, section sous l'article, « Mes commentaires », commentaires dans le centre de
  modération. Relecture `reviewer` : 4 constats importants (titre d'un brouillon visible du commentateur, club
  toujours affiché, `EN_SERVICE`, brouillons qui bloquaient) et 4 mineurs corrigés.
- Piège : `op.create_check_constraint` applique la convention de nommage (préfixe doublé) : passer `op.f(...)`.
  Un `downgrade -1` après une montée échouée descend d'une migration de trop.
- Spec 026 livrée (espace du président, R8) : « Mon club » (gestion pour le président, lecture pour les membres
  et encadreurs rattachés), propositions de fiche (description et axes) et actualités du club, deux types du
  moteur rattachés par `contenu.club_id` ; l'auteur est le président en place, transféré à la passation ;
  rédaction des articles réutilisée (`routes_de_redaction`). Relecture `reviewer` : 2 constats importants
  (commentaires affichés sous une actualité, course entre création et passation, corrigée par un verrou partagé
  sur le club) et 7 mineurs corrigés.
- Prochaine étape : pousser develop (migrations 023 à 026, volume `fichiers`), puis R9 (quiz).

### 2026-11-07 — « Quel axe » animée, spec 023 (centre de modération, articles, notifications)

- Fait : section « Quel axe » plus haute et animée (poussée sur develop). Spec 023 livrée, R6 en deux temps
  (photos en spec 024) : moteur de modération commun (ADR-0009 : `contenu`, `version_contenu`,
  `decision_moderation`, six états, quatre décisions avec motif, verrou et version, périmètre DRE, auteur jamais
  juge de son contenu), articles en Markdown restreint (`react-markdown` 10.1.0, sans HTML ni lien), pages
  `/articles`, « Mes articles », centre de modération admin, cloche et `/notifications`. +50 à la première
  approbation seulement ; le club bénéficiaire est enregistré pour R13. Relecture `reviewer` : 3 constats
  importants et 10 mineurs corrigés ou documentés. API 761 tests, site 102.
- Pièges rencontrés : l'autoflush écrit l'en-tête avant la fin d'une transition (contraintes CHECK) : faire les
  lectures avant de modifier. Deux schémas Pydantic de même nom (`Apercu`, `DecisionEntree`) cassent les types
  du site. Bun n'est pas installé : `npx -y bun@1.4.4 add …` garde `bun.lock` à jour. La lecture des mots de
  passe de démonstration est refusée à l'agent : le parcours connecté n'a pas été vérifié dans le navigateur.
- Décisions : spec 023 (photos sur le disque du VPS, modération nationale ou DRE, signature « Prénom N.,
  fonction », livraison en deux temps).
- Prochaine étape : pousser sur develop (migration `moderation_articles_notifications`), essayer le parcours
  connecté en local, puis `/spec` 024 (photos).

### 2026-11-06 (soir) — Harmonisation du barème (spec 022) et retouches de l'accueil

- Fait : nouveau design de « Quel axe » (pleine largeur, sept mascottes officielles), mascottes du podium agrandies
  et sans animation, carreaux sur son fond bleu. Spec 022 livrée : barème aligné sur le référentiel de
  gamification du 2026-11-05 (migration qui n'écrase pas un montant réglé par l'admin, 8 actions ajoutées), table
  `defi_reponse` (une réponse comptée par élève et par jour, +20 au registre), question du jour propre à chaque
  élève, correction limitée aux questions reçues, banque chargée désactivée en prod. Site : `src/lib/bareme.ts`
  pour tous les montants, Jeux à +50 / +25 pour tout quiz, Certification à 5 badges (jalons provisoires 3, 5, 7,
  9, 12), « Top 3 des lycées ». Relecture `reviewer` des specs 021 et 022 : constats corrigés (faille du visiteur,
  correction d'une autre question, contenu non validé en prod, 3 questions de santé, correction lisible sans la
  couleur). API 681 tests, site 99 tests.
- Pièges rencontrés : deux `pytest` en même temps sur la base de test (le relecteur en lançait aussi) donnent des
  centaines d'échecs trompeurs : toujours lancer la suite seule. Un `rollback` complet expire l'utilisateur de la
  session : utiliser un point de sauvegarde. `Intl` ne sépare pas les milliers pendant le rendu serveur.
- Décisions : spec 022 (part du club du quiz +25 et du défi +10 ; +50 au club pour le compte d'un élève affilié,
  Q7 revue ; rapport du club +50 proposé, après correction ; une seule réponse comptée par jour ; une question par élève).
- Prochaine étape : pousser sur develop (deux migrations : barème et `defi_reponse`), puis `/spec` R6. À faire
  valider par l'équipe : les 5 badges, le seuil de réussite d'un quiz, les 30 questions du défi.

### 2026-11-06 (suite) — Accueil : « Quel axe », défi du jour, podium (spec 021)

- Fait : spec 020 close (corrections de la relecture, poussée sur develop). Spec 021 validée et livrée
  (tâches 1–6) : API `jeux` — « Quel axe est fait pour toi ? » réservé aux élèves actifs (questions et table du
  document fonctionnel, départages côté serveur, rien d'enregistré), banque `defi_question` (30 questions,
  migration, chargement idempotent), défi du jour tiré par date et corrigé à part ; `GET /api/clubs/podium`
  sur `points.scores_des_clubs` (vide jusqu'à R13). Site : section « Quel axe » refaite d'après la maquette
  (caméléon, téléphone des mascottes, test en fenêtre, cas élève / visiteur / autre profil, retour après
  connexion par `?test=quel-axe`), bulle du défi branchée sur l'API, podium sombre avec mascottes et état
  vide. 664 tests API et 95 tests site verts ; vérifié sur ordinateur et téléphone.
- Pièges rencontrés : un seul club actif par établissement (tests du podium) ; ruff refuse les chaînes
  concaténées sans parenthèses dans une liste (ISC004) ; les captures Playwright qui ajoutent des classes avant
  l'hydratation provoquent un faux écart d'hydratation.
- Décisions : spec 021 (banque en base, podium réel avec état vide, jeu contrôlé par l'API).
- Prochaine étape : relancer la relecture `reviewer` de la spec 021, puis pousser sur develop. Faire relire les
  30 questions du défi par l'équipe nationale ; trancher les noms des axes (document du jeu contre site).

### 2026-11-06 — Seed préprod, retouches du site et affiliations (spec 020, R5)

- Fait : seed préprod finalisée (`seed_preprod.py`, `environnement` dans la config, relance sans doublon).
  Retouches du site demandées en urgence : tags de la galerie par axe, bouton de retour en haut, décors animés
  des heros (`DecorAnime`), éclairs derrière les mascottes des 7 axes, section caméléon, « Quel axe est fait
  pour toi ? », défi du jour en bulle flottante, Hall of Fame et Palmarès avec une section des éditions et une
  page par édition (compte à rebours jusqu'au 1er mars 2027), heros bleu et rouge, nouveau hero de la
  certification, choix « Particulier / visiteur » sur `/inscription` (sans formulaire). Spec 020 livrée
  (tâches 1–10) : tables `adhesion` et `rattachement`, adhésion du président reprise par la migration,
  confirmation par le président puis validation en lot par la DRE (points de sauvegarde, résultat par ligne),
  club supplémentaire réservé au national, liste des membres réservée au club, sortie au changement
  d'établissement, passation confirmée par un encadreur rattaché (Q19). Relecture `reviewer` : 0 bloquant ;
  corrigés : verrou de l'adhésion du successeur, encadreurs suspendus ignorés (`clubs/requetes.py`), 409 pour
  un successeur non membre, passation annulée quand le successeur part, verrou du club, lots triés par
  encadreur, « supplémentaire » recalculé à la lecture, texte de passation sans encadreur.
- Pièges rencontrés : le plugin du routeur réécrit le chemin de `createFileRoute` quand on déplace une route ;
  la convention de nommage doublait le préfixe d'une contrainte (utiliser `op.f()`) ; le port 8000 est pris
  en local (API sur 8003, `API_URL_INTERNE`).
- Décisions : spec 020 (1er club par la DRE, suivants par le national ; liste des membres selon `RULES.md` ;
  gestion dans `/mon-espace` ; confirmation Q19). Nouveaux heros toujours clairs.
- Prochaine étape : pousser sur develop (la migration crée les adhésions des présidents en préprod), puis
  `/spec` R6. Questions ouvertes : « 5 badges » sur le hero de la certification contre 4 paliers ; passer ou
  non les anciens heros sombres en clair.

### 2026-11-05 — Clubs et présidence (spec 019, R4)

- Fait : spec 019 livrée (tâches 1–18). API : tables `club`, `club_axe`, `club_passation`, demande et renvoi de
  l'élève, file admin filtrée par DRE (droits `clubs` sensibles, 2FA), activation atomique avec refus des
  doublures, passations proposées/annulées/décidées, compteurs admin, 546 tests verts. Site : bloc « Mon club »
  dans `/mon-espace` (formulaire `DemandeClub`, états en attente/refusée/actif, pas de CTA si l'établissement
  a déjà un club actif), `/admin/clubs` (À vérifier / Refusés / Passations), `/clubs/$id` (fiche publique
  minimale), carte des clubs sur `GET /api/clubs` (compteur réel, libellé « Aucun club enregistré »).
  Vérifié sur téléphone (viewport mobile) : carte, fiche, 404, espace président. Relecture `reviewer` :
  0 bloquant, 4 constats « à corriger » corrigés (CTA conservateur, échec clubs neutre, texte de passation,
  description non inventée) + `libelleAxes` employé et tests `BlocClub`.
- Pièges rencontrés : l'API tournait sans `SITE_ORIGINE` cohérent (port 8002, site 3002) ; la seed ne créait
  pas les clubs si elle avait déjà tourné sans eux — relancer `python -m app.seed_dev`. `RouterProvider` ne
  rend rien en test sans `router.load()` dans `act`.
- Décisions : notes ADR-0003 (le club n'a pas de compte) et ADR-0008 (file clubs, mêmes règles 2FA que les
  encadreurs) ; `SECURITY.md` et `ARCHITECTURE.md` à jour.
- Prochaine étape : `/spec` R5 — Affiliations des élèves et rattachements des encadreurs.

### 2026-11-04 — Compte encadreur (spec 018, R3)

- Fait : spec 018 livrée. Domaine `encadreurs` (inscription en attente, `verification.py` : file filtrable par DRE,
  activation avec +100 de bienvenue en une transaction idempotente, refus motivé, renvoi de l'encadreur,
  `encadreur_actif`) ; API et site (`/inscription?profil=encadreur`, espace encadreur, `/admin/encadreurs`
  avec 2FA et compteur), OpenAPI et types régénérés. Relecture du sous-agent `reviewer` : 3 constats importants
  corrigés (version envoyée par le site à l'activation **et** au refus, verrou `Utilisateur` à la décision,
  plus aucun contenu d'e-mail dans les journaux), 4 mineurs traités. Vérifié en format téléphone : boucle
  complet refusé → renvoi → en attente. Prérequis R4/R5.
- Pièges rencontrés : le `fastapi dev` de l'utilisateur tourne sur le port 8001 (le site de 3000 proxifie vers
  8000, qui sert une autre application) ; hors production, les e-mails ne sont plus journalisés : l'invitation
  admin renvoie le lien par `lien_de_test`.
- Décisions : sans objet (reprise). Note : `Row._tuple()` remplacé par `tuple()` (dépréciation SQLAlchemy 2.1).
- Prochaine étape : `/spec` R4 — Clubs et présidence (questions de cadrage posées, dossier
  `docs/specs/019-clubs-et-presidence/` ouvert, spec non encore écrite).

### 2026-11-04 — Compte élève et registre des points (spec 017, R2)

- Fait : spec 017 livrée. Domaine `points` (registre `mouvement_points` idempotent, semestres sans
  chevauchement garanti par la base, barème complet du PRD réglable) et domaine `eleves` (inscription en une
  transaction avec +100, pseudonyme unique en alphabet latin, établissement proposé, espace élève, mot de
  passe). Admin : onglets Points, fiche d'un élève (pseudonyme imposé, mot de passe provisoire),
  propositions d'établissement acceptées ou remplacées. Relu par le sous-agent `reviewer` : 6 constats
  importants corrigés (deux erreurs 500, limites d'essais, alerte de semestre). Correctif du déploiement :
  `CLE_CHIFFREMENT` passée au conteneur des migrations.
- Pièges rencontrés : `compose.yaml` est pris dans la version déployée, pas dans `main` ; relancer un run en
  échec ne profite donc pas d'un correctif du compose. La table `tentative_connexion` sert aussi aux limites
  d'inscription et de changement d'email : seules les lignes `en_cours = false` comptent pour la connexion.
- Décisions : inscriptions fermées par défaut en HTTPS (`INSCRIPTIONS_OUVERTES`), ADR-0004 accepté.
  Charte provisoire à faire valider (porteur du projet et juriste, avec le consentement Q8).
- Prochaine étape : ouvrir les inscriptions en préproduction (`INSCRIPTIONS_OUVERTES=true` dans son `.env`),
  créer le premier semestre depuis l'admin, puis `/spec` pour R3 (compte encadreur).

### 2026-11-04 — Référentiel (spec 016, R1)

- Fait : spec 016 livrée. Tables `dre`, `iesg`, `etablissement` et `axe`, chargées par la migration
  depuis `backend/alembic/donnees/annuaire.json` (7 DRE, 19 IESG, 838 établissements, 7 axes
  d'intervention). Le périmètre des collaborateurs devient une clé étrangère vers `dre`. Routes
  publiques `/api/referentiel/*` et admin `/api/admin/referentiel/*` (verrou de version, journal,
  désactivation sans suppression). Écrans `/admin/referentiel` ; carte des clubs, accueil et formulaire
  du Génie Imhotep lisent l'API ; `src/lib/etablissements.ts` supprimé. Relu par le sous-agent
  `reviewer`, constats 1 à 10 corrigés.
- Pièges rencontrés : deux `pytest` lancés en même temps se cassent mutuellement (la base de test est
  recréée à chaque run). Les modèles admin doivent importer ceux du référentiel pour la clé étrangère.
- Décisions : Q1 validée (les 7 axes d'intervention remplacent ceux de santé publique) ; 6 doublons
  de l'annuaire écartés ; le Hall of Fame garde les noms historiques des régions. Non traité : la page
  d'accueil peut attendre l'API jusqu'à 5 s si elle ne répond pas (constat 11, à surveiller).
- Prochaine étape : préparer le VPS de préproduction, puis `/spec` pour R2 (compte élève et registre
  des points).

### 2026-11-04 — Espace admin lot 1, comptes de démonstration et roadmap

- Fait : spec 015 livrée (collaborateurs et droits, double authentification, journal d'audit, annuaire,
  exports), relue par le sous-agent `reviewer` et corrigée. Seed `python -m app.seed_dev` (11 comptes
  `dev.*`, accès dans `.comptes-dev.local`). Refonte des pages Hall of Fame et Connexion. Quatre CDC
  reçus (admin, élève, club et président, encadreur), transcrits dans `docs/cdc/` ; PRD réécrit,
  [roadmap](ROADMAP.md) en 8 phases ; Q17 à Q20 et Q28 validées, règle du pseudonyme dans `RULES.md`.
- Pièges rencontrés : le port 8000 est pris par un autre projet, l'API locale tourne sur 8001
  (`API_URL_INTERNE`). `uv` est dans `~/.local/bin`, absent du PATH du terminal de l'utilisateur.
- Décisions : [ADR-0008](decisions/0008-droits-des-collaborateurs-et-double-authentification.md).
- Prochaine étape : préparer le VPS de préproduction, puis `/spec` pour R1 (référentiel DRE,
  établissements, axes).

### 2026-11-02 — Préparation du déploiement sur VPS

- Fait : branche `develop` créée, tout poussé sur `develop` et `main` (`f07a23e`), première CI au vert. Images Docker, pile `deploy/`, workflow `deployer.yml`.
- Pièges rencontrés : les secrets d'environnement GitHub ne sont pas disponibles sur un dépôt privé en Free, d'où des secrets au niveau du dépôt et un seul VPS.
- Décisions : [ADR-0007](decisions/0007-deploiement-vps-docker-compose.md).
- Prochaine étape : préparer le VPS en suivant `deploy/README.md`, puis vérifier le premier déploiement en preprod.

### 2026-11-02 — Spec 001 : connexion et rôles

- Fait : API (`backend/app/comptes/`), page `/connexion`, page `/mon-espace`, en-tête de l'accueil, commande de création de compte. Rien n'est commité.
- Pièges rencontrés : la relecture a trouvé un contournement des limites d'essais par requêtes simultanées et une erreur 500 sur une saisie piégée, tous deux corrigés. `router.clearCache()` ne suffit pas à vider les données d'un compte : le routeur remet la page en cache en la quittant, d'où `gcTime: 0`.
- Décisions : ADR-0006 (même origine). Blocage d'une adresse partagée accepté pour l'instant, à revoir dans la spec 002.
- Prochaine étape : réponses aux questions du PRD, puis spec 002 (hébergeur) ou 003 (clubs).

### 2026-11-02 — Cadrage à partir du cahier des charges

- Fait : PRD, architecture, design, règles, sécurité, tests, backlog et CI remplis à partir de `docs/cahier-des-charges.md`. Formatage Prettier de tout le site pour que le lint passe.
- Pièges rencontrés : le cahier des charges contredit le site sur les 7 axes et les régions (Q1, Q2). `bun audit` signale 13 failles élevées (`TASKS.md`). La CI n'avait encore jamais tourné.
- Décisions : ADR-0002 (accepté), ADR-0003 à ADR-0005 (proposés). Hypothèses Q1 à Q16 dans `docs/PRD.md`.
- Prochaine étape : obtenir les réponses aux questions du PRD, puis `/spec` sur 001 — Connexion et rôles.
