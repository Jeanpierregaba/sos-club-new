# TASKS

<!--
Vue d'ensemble de l'avancement, mise à jour en continu (et par /fin-de-session).
Une ligne par fonctionnalité, avec un lien vers sa spec ; le découpage fin en tâches est dans
docs/specs/NNN-nom/tasks.md. Les petites tâches isolées (bug, retouche) peuvent vivre ici directement.
-->

## En cours

- [ ] [059 — Rôles et permissions des collaborateurs](docs/specs/059-roles-et-permissions/spec.md) : implémentée, relue et auditée le 2026-12-01 ; reste la vérification au navigateur (375 px des rôles et des super-administrateurs, clavier), le guide du super-administrateur et le déploiement de la migration `c41d9e7a2f58` ([tâches](docs/specs/059-roles-et-permissions/tasks.md))
- [ ] [058 — Forums créés et animés par les encadreurs](docs/specs/058-forums/spec.md) : implémentée, relue, auditée et vérifiée au navigateur le 2026-12-01 ; reste le déploiement de la migration `e2c8a5f0b631`, le droit « Forums » à donner aux modérateurs déjà en poste et, avant la production, l'avis du juriste, la durée de conservation et le contact d'urgence ([ADR-0017](docs/decisions/0017-echanges-dans-les-forums.md), [tâches](docs/specs/058-forums/tasks.md))
- [ ] [057 — Certification réservée aux élèves](docs/specs/057-certification-reservee-aux-eleves/spec.md) : implémentée, relue et vérifiée au navigateur le 2026-12-01 ; reste le déploiement de la migration `b7d30f5ac914` (compter et prévenir les encadreurs certifiés avant la prod) ([tâches](docs/specs/057-certification-reservee-aux-eleves/tasks.md))
- [ ] [056 — Rapports d'activité par axe](docs/specs/056-rapports-par-axe/spec.md) : implémentée, relue et vérifiée le 2026-12-01 ; reste le coup d'œil sur l'archive de l'équipe et le déploiement ([tâches](docs/specs/056-rapports-par-axe/tasks.md))
- [ ] [055 — Mot de passe des collaborateurs](docs/specs/055-mot-de-passe-des-collaborateurs/spec.md) : implémentée, relue et vérifiée au navigateur le 2026-11-30 ; reste le déploiement ([tâches](docs/specs/055-mot-de-passe-des-collaborateurs/tasks.md))
- [ ] [054 — Annonce « Le site officiel est en ligne » (preprod)](docs/specs/054-annonce-site-officiel/spec.md) : implémentée, relue et vérifiée au navigateur en local le 2026-11-30 ; reste à l'activer sur la preprod ([tâches](docs/specs/054-annonce-site-officiel/tasks.md))
- [ ] [053 — Statut des élèves, rôle des encadreurs et bureau du club](docs/specs/053-statut-eleves-et-encadreurs/spec.md) : implémentée et relue le 2026-11-30, critères d'acceptation vérifiés par les tests ; reste la vérification au navigateur des écrans connectés, et la migration `5e3a9c71d204` à déployer ([tâches](docs/specs/053-statut-eleves-et-encadreurs/tasks.md))
- [ ] [052 — Site en anglais et en allemand](docs/specs/052-traduction-anglais-allemand/spec.md) : implémentée et relue le 2026-11-24 ; reste la relecture des traductions par l'équipe avant la fusion dans `main`, et plus tard : traduire le test « Quel axe » de l'accueil (élève connecté) et la description d'une 404 sous `/en` ou `/de` ([tâches](docs/specs/052-traduction-anglais-allemand/tasks.md))
- [ ] [049 — Ouverture au public : banque officielle, remise à zéro, 3 vies, favicon](docs/specs/049-ouverture-banque-officielle/spec.md) : implémentée, relue et fusionnée dans main le 2026-11-23 ; reste à lire le journal du déploiement de la prod ([tâches](docs/specs/049-ouverture-banque-officielle/tasks.md))
- [ ] [046 — Temps passé sur les quiz et la certification d'un inscrit](docs/specs/046-temps-quiz-certification/spec.md) : implémentée et relue le 2026-11-20 ; reste la vérification au navigateur avec une connexion admin et le déploiement de la migration `e4a7c2d9b6f1` ([tâches](docs/specs/046-temps-quiz-certification/tasks.md))
- [ ] [045 — Fiche d'un inscrit : modification, registre complet et parcours](docs/specs/045-fiche-inscrit-complete/spec.md) : implémentée et relue le 2026-11-20 ; reste la vérification au navigateur avec une connexion admin ([tâches](docs/specs/045-fiche-inscrit-complete/tasks.md))
- [ ] [044 — Partages : carte de classement et partages d'articles vérifiés (R17)](docs/specs/044-partages/spec.md) : implémentée et relue le 2026-11-20, critères d'acceptation vérifiés le 2026-11-26 (76 tests API, suite complète et site verts) ; reste la vérification au navigateur (déclaration, décision dans la file avec une connexion admin, carte téléchargée) ([tâches](docs/specs/044-partages/tasks.md))

## À faire

Ordre et contenu de chaque spec : [`docs/ROADMAP.md`](docs/ROADMAP.md). Chaque spec livre le parcours
utilisateur et son module admin. Les questions Q renvoient à `docs/PRD.md`.

**Phase 0 — Stabiliser**

- [ ] 002 — Préproduction en ligne : fichiers de déploiement prêts (`deploy/`), reste à préparer le VPS et à vérifier le premier déploiement
- [x] Faire trancher les questions bloquantes de la phase 1 par le porteur du projet (Q17 à Q20, Q28), validées le 2026-11-04

**Phase 1 — Comptes et clubs (P0, jalon A)**

- [x] R4 — Clubs et présidence : création par l'élève président, validation, passation, carte des clubs réelle ; amender l'ADR-0003 (Q5, Q6, Q16, Q19)
- [x] R5 — Affiliations des élèves et rattachements des encadreurs (Q16, Q18)

**Phase 2 — Modération et publications (P0, jalon A)**

- [x] R6 — Centre de modération, articles et notifications internes (spec 023, ADR-0009)
- [ ] Question du jour : un élève dont la question est la publique de la veille peut en lire la correction sans compte (trouvé par la spec 053)
- [ ] Purge des notifications lues de plus d'un an (signalée par la spec 023)
- [ ] Balayage des fichiers orphelins du stockage (signalé par la spec 024)

**Phase 3 — Quiz et certification (P0)**

- [x] R9 — Quiz chronométrés et banque de quiz (Q11, Q12, Q24) : [spec 027](docs/specs/027-quiz/spec.md)
- [x] R10 — Ressources et fascicules (Q11) : [spec 028](docs/specs/028-bibliotheque/spec.md)
- [x] R11 — Certification Génie Imhotep : 12 quiz, 5 badges, certificat (Q24, Q25) : [spec 029](docs/specs/029-certification/spec.md)

**Phase 4 — Rapports (P0)**

- [ ] R12 — Rapports d'activités, rapports mensuels et bilans (Q22, Q29)

**Phase 5 — Classements (P0, jalon B)**

- [ ] Avant l'ouverture : récépissé de l'IPDCP, avis juridique, sauvegardes hors du VPS, audit de sécurité (Q8, Q9)

**Phases 6 à 8 — Après l'ouverture (P1, P2)**

- [x] R17 — Partage du classement et partages vérifiés (Q23) : [spec 044](docs/specs/044-partages/spec.md)
- [ ] R18 — Forums et co-animation, avec un ADR sur les échanges entre élèves (Q26)
- [ ] R19 — Comptes visiteurs (Q27) : le choix « Particulier / visiteur » est déjà sur `/inscription`, sans formulaire ; le PRD exclut la certification des visiteurs alors que la page l'annonce, à trancher dans la spec
- [ ] R20 — Capsules vidéo par axe
- [ ] R21 — Campagnes et pages institutionnelles
- [ ] R22 — Détection d'anomalies et analyses
- [ ] R23 — Chatbot SOS, avec un ADR (Q26)

- [ ] Suites de la spec 033 (cahier des charges « Gestion, activation et suivi des Clubs Santé ») : rapports d'activité adressés aux encadreurs du club (R12 amendé), agenda du club (R16 amendé), année académique et remise à zéro annuelle des points (amende ADR-0004, R13, R14), archives par année ; retrait d'un élève par l'équipe depuis le suivi des clubs ; une future suppression de compte élève ou encadreur devra appeler `recalculer_clubs_du_membre`
- [ ] Avant la fusion dans `main` : passer la migration `4b93d2491b34` sur une copie de la base de préprod (une DRE au code inconnu la fait échouer) et ajouter la ligne cron des échéances sur le VPS (`deploy/README.md`, étape 8 bis)

- [ ] Suites de la spec 038 (relecture du 2026-11-15) : filtres par club et par date dans la file de modération ; « reçu » calculé sur les encadreurs présents à la soumission (aujourd'hui : ceux du club à la lecture) ; correction motivée visant le compte d'un club au registre ; résumé public d'un rapport avec les pages publiques des clubs (R21)

### Petites tâches

- [ ] Mettre à jour les dépendances du site : 13 failles élevées signalées par `bun audit` (zod, vite, nanoid…), puis rendre cet audit bloquant dans la CI
- [ ] Remplacer les liens vers des pages absentes et les contenus provisoires de l'accueil au fil des specs (dates d'Agenda, chiffres des clubs)
- [ ] Pages du menu : brancher sur l'API les contenus repris du site de référence (agenda, magazine, bibliothèque, Hall of Fame, quiz), mettre en ligne les fichiers (plaquette, documentaire, documents de la bibliothèque, liens en `#`) et ouvrir les formulaires d'inscription Génie Imhotep ; faire confirmer les 6 doublons de l'annuaire écartés au chargement du référentiel (5 dans l'IESG Aného, 1 dans celle de Dapaong)
- [ ] Défi du jour : faire relire les 30 questions de `backend/app/jeux/banque_initiale.py` par l'équipe nationale ; en prod, `python -m app.jeux.banque_initiale` les charge désactivées, à activer après relecture ; agrandir la banque ; écran admin de la banque avec les quiz (R9)
- [ ] Noms des axes : le document du jeu « Quel axe » (« Gamification & Bourses », « Leadership & Masculinité positive »…) diffère du site (« Bourses & excellence », « Leadership & mentorat »…) : faire trancher et aligner
- [ ] Faire valider par l'équipe nationale (référentiel du 2026-11-05) : noms, visuels et jalons des 5 badges (provisoires sur `/certification` : 3, 5, 7, 9, 12 quiz), seuil de réussite d'un quiz, plafonds et preuve des partages, barème encadreur
- [ ] Déployer la migration `a94e61c7d025` (2026-12-01) : elle retire « (spec 049) » et « (spec 050) » des descriptions de quiz lues par les joueurs
- [ ] Espace admin : des motifs montrent encore « (spec 049) » ou « (spec 050) » (quiz dépubliés, registre des points, certificats) ; les nettoyer à l'affichage seulement, les migrations les comparent à l'identique
- [ ] Renommer le paquet `tanstack_start_ts`
- [ ] Suite Playwright des parcours de connexion (garde, en-tête, retour arrière), vérifiés à la main pour l'instant, avant l'ouverture

## Terminé

- [x] [048 — Vies quotidiennes et chrono de 15 secondes](docs/specs/048-vies-et-chrono-15s/spec.md) (close le 2026-11-26 : vies du jour comptées à partir des parties, communes aux jeux et à la certification, 3 par jour depuis la spec 049 ; seule une partie ratée en coûte une, une partie en cours en réserve une, recharge à minuit, essais de l'équipe exclus ; 15 s par question pour les nouvelles parties ; vies affichées et lancement bloqué à 0 sur le site. Vérification au navigateur non faite)
- [x] [051 — Suivi d'activité de la plateforme (super-administrateur)](docs/specs/051-suivi-activite/spec.md) (close le 2026-11-24 : mesure d'audience interne et anonyme (ADR-0014), empreinte du jour sans cookie ni IP, exclusions GPC/DNT/robots/admins/maintenance, purge horaire à 90 jours sans changer les totaux ; page `/admin/activite` du super-administrateur en 8 blocs avec période précédente et export CSV agrégé ; relue par `reviewer`, suite complète verte. Suites : vérification au navigateur de `/admin/activite` connecté en super-administrateur ; `SITE_ORIGINE` du `.claude/launch.json` local sur le port 3001 à aligner ; « Idées pour plus tard » de la spec)
- [x] [050 — Livres Génie Imhotep, 100 quiz Jeux et badges nommés](docs/specs/050-livres-et-100-quiz/spec.md) (close le 2026-11-23 : les 4 livres de l'Académie Génie Imhotep publiés dans la bibliothèque au déploiement, lisibles et téléchargeables ; les 80 quiz Jeux dépubliés avec motif et remplacés par 100 quiz sur les 1 000 questions, partagées avec la certification ; barème 40/30/20/10 ; cartes de la certification titrées par le nom des badges. Décision du 2026-11-23 : les points gagnés sur les 80 quiz sont gardés, même si les mêmes questions rapportent à nouveau sur les 100. Suite : lire le journal du chargement des livres au déploiement)
- [x] [047 — Mode maintenance du site](docs/specs/047-mode-maintenance/spec.md) (close le 2026-11-21 : état singleton en base, survit aux redémarrages ; bascule réservée au super-administrateur avec double authentification, journalisée et idempotente ; pendant la maintenance, l'API répond 503 `X-Raison: maintenance` sauf connexion, déconnexion, session courante et état public, `/health` reste ouvert ; le site affiche la page dédiée avec les mascottes et le texte fixe, seuls les super-administrateurs connectés contournent ; bandeau de désactivation dans l'espace admin. Vérifié au navigateur : activation, blocage visiteur, connexion super-admin pendant la maintenance, désactivation, journal)
- [x] [043 — Banque de 1 000 questions, certification de niveau expert et suivi des candidats](docs/specs/043-banque-1000-et-certification-expert/spec.md) (lot 7 de 78 QCM lu du document Word, bonne réponse en gras contrôlée sur la grille de l'animateur ; 20 quiz de certification de 10 questions, 200 distinctes, des défis Expert d'abord ; page « Suivi » : candidats, entonnoir, DRE, semaines, export national motivé ; nom réel d'un élève réservé au national avec double authentification, aussi pour les listes des certificats et des badges). Suites : vérification au navigateur de la page « Suivi » (connexion admin) ; relecture de `certification_expert.json` par l'équipe nationale (places 17 à 20 inégales entre les défis 95, 99 et 100) ; un collaborateur de DRE peut-il révoquer un certificat hors de sa DRE (antérieur à la 043) ?
- [x] Fusion des doublons d'établissements — [spec 042](docs/specs/042-fusion-des-etablissements/spec.md) (close le 2026-11-18, à partir de l'[analyse des doublons](docs/analyses/doublons-etablissements.md) : environ 120 doublons certains nés de l'import de la spec 035 ; page « Doublons probables » calculée à la demande (même nom, nom proche, même prononciation, dans une DRE), « Pas un doublon » et « Rétablir » ; « Fusionner » remplace « Remplacer par… » : élèves et encadreurs rejoignent le gardé, le club au-delà de « en constitution » le suit avec son identifiant et ses points, un club en constitution est clos et ses demandes passent au club restant, deux vrais clubs sont refusés ; absorbé inactif avec renvoi, qui ne réserve plus son nom ; journal des identifiants déplacés. Suites : vérification au navigateur avec un compte admin ; anciens noms comme alias de recherche ; annulation d'une fusion ; fusion de deux vrais clubs ; traitement des ~120 paires en préprod puis en prod)
- [x] R16 — Agenda et invitations (Q22) — [spec 041](docs/specs/041-agenda-et-invitations/spec.md) (close le 2026-11-18 : événements de club proposés par les encadreurs ou le président et publiés par la modération, +30 à l'encadreur auteur ; événements nationaux et régionaux publiés directement par l'équipe, dans son périmètre, journalisés ; invitation des membres actifs, réponses Participe / Peut-être / Non jusqu'au début, places sous verrou, rappel la veille ; pointage des présents après le début ; annulation motivée, motif réservé aux invités ; lien d'un rapport d'activité avec un événement, un seul rapport par événement ; `/agenda` public filtré, sans nom d'élève, heures de Lomé stockées en UTC. Suites : visuel de l'événement ; accès de l'équipe à la liste nominative des réponses depuis l'admin ; parcours connectés à vérifier au navigateur)
- [x] Fiches d'inscription : élève, encadreur et visiteur, e-mails (R19 avancé) — [spec 030](docs/specs/030-fiches-d-inscription/spec.md) (close le 2026-11-17 : fiche d'adhésion complète en 4 étapes, lue par l'élève et par l'équipe habilitée sous double authentification, journalisée ; téléphone et discipline de l'encadreur ; compte visiteur confirmé par un code e-mail, 30 saisies par IP, quiz jeux sans points ; gabarit d'e-mail commun ; en HTTPS sans SMTP, 503. À trancher : accès d'un collaborateur de DRE à la fiche depuis l'interface ; la fiche complète doit figurer dans la déclaration à l'IPDCP avant toute donnée réelle)
- [x] Quiz santé (922 QCM) jouables sans compte — [spec 031](docs/specs/031-quiz-sante-sans-compte/spec.md) (livré en urgence le 2026-11-09 et le 2026-11-10, spec écrite après coup le 2026-11-17 : joueur « invite » reconnu par un cookie à part, 3 quiz d'essai sans points puis compte visiteur, 30 joueurs par IP et par heure, purge à 7 jours ; correction en vert ou rouge et récapitulatif des erreurs pour les jeux, ADR-0004 amendé ; les 34 quiz d'origine sont dépubliés par la spec 034, leurs QCM restent la réserve des 100 défis)
- [x] R15 — Cartes numériques de l'élève et de l'encadreur, QR code de vérification (Q8, Q30) — [spec 040](docs/specs/040-cartes-numeriques/spec.md) (2026-11-16 : carte membre et carte encadreur délivrées automatiquement, numéros `CS-M-` et `CS-E-` uniques jamais réattribués, validité calculée à chaque lecture ; « Ma carte » en PDF et PNG ; QR vers `/carte/<code>` qui montre type, numéro, club et statut, sans nom, `noindex`, 60 vérifications par IP et par heure ; suspension et réactivation motivées par l'équipe. Suites : photo, renouvellement du code, R17 partage, R22 historique des vérifications ; la carte d'un ancien élève reste valide ; à trancher : club affiché sur la page publique sans choix de l'élève)
- [x] Q4 — Réinitialisation du mot de passe — [spec 039](docs/specs/039-reinitialisation-du-mot-de-passe/spec.md) (2026-11-16 : par l'encadreur pour les membres confirmés de son club, motif, 10 par jour, notification et bandeau de l'élève ; par l'équipe avec le même marqueur ; « mot de passe oublié » par e-mail pour les encadreurs activés et les visiteurs confirmés)
- [x] R12 — Rapports d'activité, rapports mensuels et bilans semestriels (Q22, Q29) — [spec 038](docs/specs/038-rapports-d-activite/spec.md) (2026-11-15 : trois modèles dans le moteur de modération, justificatifs PDF, Word et photos, « reçu / consulté », doublons liés sans point, compte collectif du club au registre, archive admin, CSV sans nom d'élève, PDF des rapports approuvés)
- [x] R14 — Clôture de semestre et Top 3 (Q21, Q25) — [spec 037](docs/specs/037-cloture-de-semestre-et-top-3/spec.md) (2026-11-15 : gel, contrôle, validation annulable et publication du Top 3, palmarès sur `/hall-of-fame`, distinctions dans l'espace élève ; reste à trancher : le pseudonyme publié à retirer, le club affiché sans choix de l'élève)
- [x] [036 — Classements et tableaux de bord](docs/specs/036-classements-et-tableaux-de-bord/spec.md) (R13 : page `/hall-of-fame` DRE et national pour élèves, encadreurs et clubs, semestre et historique ; rangs personnels et classement interne privé du club ; registre admin filtrable, corrections motivées et annulations journalisées, nationales, sous double authentification ; seuls les totaux positifs sont classés. Question ouverte : club affiché sans choix de l'élève, voir la spec)
- [x] [035 — Annuaire national des établissements du Secondaire I](docs/specs/035-annuaire-secondaire-i/spec.md) (2 396 collèges importés avec préfecture et ordre, noms en casse normale, doublons de nom approchant créés à part ; recherche publique et back office filtrable ; activation des clubs au seuil inchangée ; retour de migration refusé si un établissement importé a déjà des membres)
- [x] [034 — Gamification de l'élève : 100 quiz sur 4 niveaux, étoiles, carte Gold, club à 50 %](docs/specs/034-gamification-eleve-4-niveaux/spec.md) (ADR-0012 : le club reçoit la moitié de chaque gain de l'élève en demi-points ; 100 quiz Jeux sur 4 niveaux, 4 étoiles et carte Gold ; certification à 20 places ; année académique de septembre à juillet, clôture qui fige le classement régional, anciens élèves ; tableau de bord élève et admin des années)
- [x] [033 — Activation automatique des clubs](docs/specs/033-activation-des-clubs/spec.md) (cahier des charges du 2026-11-10, ADR-0011 : le club naît à la première affiliation et s'active seul à 3 encadreurs + 21 élèves confirmés ; régularisation de 15 jours, suspension et retour automatique ; désistement signalé par un encadreur et confirmé par l'équipe ; « Mon Club Santé » pour l'encadreur, suivi des clubs pour l'équipe ; carte nationale à trois chiffres réels et régions ; commande quotidienne des échéances ; demande de club, adhésion par le président et rattachements manuels retirés)
- [x] [032 — « Quel axe est fait pour toi ? » : 7 questions, 3 participations](docs/specs/032-quel-axe-7-questions/spec.md) (parties gardées par l'API, reprise sur un autre appareil, réponse enregistrée à chaque choix ; limite de 3 tenue par le verrou du compte et des contraintes uniques ; résultat principal + 2 axes complémentaires, historique et partage dans le jeu et « Mon espace » ; aucun point ; parties effacées avec le compte)
- [x] [029 — Certification Génie Imhotep](docs/specs/029-certification/spec.md) (R11 : quiz de certification sur 12 places jouées dans l'ordre, sans les +50 ; 5 badges aux paliers réglables et versionnés (+500 pour l'élève) ; certificat unique (+1 000 élève ou encadreur) au numéro non devinable, PDF au seul titulaire avec QR code, vérification publique sans nom complet, club au choix de l'élève ; révocation motivée qui retire les points, réémission ; club bénéficiaire enregistré pour R13)
- [x] [028 — Bibliothèque : ressources et fascicules](docs/specs/028-bibliotheque/spec.md) (R10 : magazines, guides, fiches, affiches et fascicules en PDF, publiés à deux personnes avec validateur nommé ; PDF contrôlé et réécrit par pypdf, servi en flux ; « À la Une », filtres, compteur de téléchargements sans donnée personnelle ; bibliothèque publique)
- [x] [027 — Quiz chronométrés et banque de quiz](docs/specs/027-quiz/spec.md) (R9 : partie arbitrée par le serveur, envoi question par question, 5 s + 2 s de tolérance, tirage de 15 questions dans une réserve, score seul à la fin ; +50 à la première réussite d'un élève ; banque publiée à deux personnes avec validateur médical ; paramètres versionnés ; mode test sans trace)
- [x] [026 — Espace du président](docs/specs/026-espace-du-president/spec.md) (R8 : « Mon club » pour le président, lecture pour les membres et encadreurs ; propositions de fiche et actualités du club modérées, signées du club, sans point ; passation qui transmet les contenus)
- [x] [025 — Commentaires prémodérés](docs/specs/025-commentaires/spec.md) (R7 : type `commentaire` du moteur ADR-0009, rattaché à l'article ; élèves et encadreurs actifs, liste à plat, +5 dans la limite de 5 par jour, 20 envois par jour au plus ; auteur de l'article notifié ; retrait par l'auteur)
- [x] [024 — Photos des articles](docs/specs/024-photos-des-articles/spec.md) (disque du VPS derrière `Stockage`, ADR-0010 ; attestation Q8 ; WebP sans métadonnées ; couverture et galerie, 5 photos de 8 Mo ; purge à 90 jours ; volume sauvegardé)
- [x] [023 — Centre de modération, articles et notifications](docs/specs/023-moderation-et-articles/spec.md) (moteur commun ADR-0009 : six états, versions, quatre décisions, périmètre DRE ; articles en texte, pages publiques, cloche des notifications ; +50 à la première approbation, club bénéficiaire enregistré pour R13)
- [x] [022 — Harmonisation du barème](docs/specs/022-harmonisation-bareme/spec.md) (référentiel de gamification du 2026-11-05 : barème unique API, admin et site ; question du jour à +20, une réponse par élève et par jour, question propre à chaque élève)
- [x] [021 — Accueil : « Quel axe », défi du jour, podium](docs/specs/021-accueil-jeux-decouverte/spec.md) (jeu de découverte réservé aux élèves, banque de défis en base, Top 3 des lycées avec état d'attente)
- [x] [020 — Affiliations et rattachements](docs/specs/020-affiliations-et-rattachements/spec.md) (R5 : adhésion de l'élève confirmée par le président puis validée en lot par la DRE, rattachement des encadreurs avec club supplémentaire réservé au national, liste des membres, passation confirmée par un encadreur rattaché — Q19)
- [x] [019 — Clubs et présidence](docs/specs/019-clubs-et-presidence/spec.md) (R4 : demande de création par l'élève président, vérification par DRE, carte et fiches publiques, passations de présidence)
- [x] [018 — Compte encadreur](docs/specs/018-compte-encadreur/spec.md) (R3 : inscription en attente d'activation, +100 de bienvenue après vérification, file admin filtrable par DRE, refus motivé et renvoi de demande)
- [x] [017 — Compte élève et registre des points](docs/specs/017-compte-eleve/spec.md) (R2 : inscription avec pseudonyme et établissement proposé, +100 de bienvenue, espace élève, registre `mouvement_points`, semestres et barème réglables dans l'admin)
- [x] [016 — Référentiel : DRE, IESG, établissements et axes](docs/specs/016-referentiel/spec.md) (R1 : 7 DRE, 19 IESG, 838 établissements, 7 axes d'intervention, écrans admin, carte des clubs branchée sur l'API)
- [x] [015 — Espace administrateur, lot 1 : les fondations](docs/specs/015-espace-admin/spec.md) (tableau de bord, collaborateurs et droits, double authentification, journal, annuaire, exports)
- [x] [001 — Connexion et rôles](docs/specs/001-connexion-et-roles/spec.md)
- [x] Installer le backend FastAPI et PostgreSQL (ADR-0001), sans schéma ni lien avec le site pour l'instant
- [x] Retirer les dépendances et les mentions de Lovable (reste à couper la liaison côté Lovable)
- [x] Cadrage à partir du cahier des charges, avec les hypothèses Q1 à Q16 à confirmer
