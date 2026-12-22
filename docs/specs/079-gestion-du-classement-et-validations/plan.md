# 079 — Plan technique

## Approche

Le classement est calculé à chaque lecture à partir des conditions du moment : c'est pour cela que tout le fait bouger.
On ajoute une **place** par personne ou club classé. Le classement montre qui remplit les conditions **ou** qui a une
place non libérée. Seul un super-administrateur libère une place. Les points restent une somme du registre (ADR-0004).

Une garantie qui ne dépend pas de la cause : une fonction `synchroniser` compare les places et les conditions, crée les
places manquantes et ouvre les sorties à valider. Elle couvre aussi les causes liées au temps (fiche en retard, délai
d'un club échu), qui n'ont pas d'événement. Elle tourne toutes les 15 minutes, et les actions connues l'appellent dans
leur propre transaction, **avant** de changer l'état.

Écartés : publier des photos du classement (les gains ne seraient plus en direct) ; bloquer chaque action séparément
(une cause oubliée suffirait à percer la règle).

Décision structurante : ADR-0024, qui amende les ADR-0008, 0013, 0016 et 0023.

## Données

Une migration Alembic :

- `place_classement` : une personne **ou** un club, club et DRE figés, état (`classee`, `maintenue`, `liberee`,
  `exclue`), causes maintenues, motif, auteur, dates, version. Unique par personne et par club. Écart à l'implémentation :
  le masquage reste sur `utilisateur.masquer_des_classements`, qui existe déjà et ne vaut que pour les personnes ; son
  motif va au journal ([ADR-0024](../../decisions/0024-une-place-gardee-au-classement-et-des-departs-valides.md)).
- `verification_places` : la date de la dernière vérification complète.
- `demande_validation` : type (`suppression`, `retrait_affiliation`, `changement_etablissement`, `sortie_classement`,
  `baisse_points`), cible, cause, motif, demandeur, état, décision, dates, version. Un index unique partiel garantit une
  seule demande en cours par type et par cible.
- Reprise : une place pour chaque personne et club classés le jour de la mise à jour.
- **À confirmer, car ces données ne reviennent pas au retour arrière** : `utilisateur.masquer_des_classements` remis à
  faux pour tous (le journal garde la trace de chaque choix), et suppression des droits `points:modifier` déjà donnés à
  des rôles.

## API

- Nouveau domaine `app/validations/` : demandes, décisions, files, périmètre par DRE.
- `app/points/places.py` : `synchroniser`, `retenir`, `liberer` ; `app/points/gestion.py` : liste filtrée et gestes du
  module, sous `/api/admin/classement`, avec `exiger_super_admin_pour("classement:gerer")`.
- `points/classements.py`, `annees.py`, `clotures.py` : lisent les places. `points/service.py` : `demander_annulation`,
  utilisée par les partages, la certification et le championnat ; `annuler` reste réservée à la validation.
- `points/router.py` : toutes les écritures passent au super-administrateur.
- `admin/catalogue.py` : modules `suppressions` et `retraits` (consulter, approuver), sensibles ; `points` perd
  « modifier » ; « Gestion du classement » rejoint les droits réservés.
- `comptes/effacement.py`, `clubs/affiliations.py`, `eleves/service.py`, `admin/router.py` : créent une demande au lieu
  d'agir. La route `PATCH /comptes/classements` est supprimée.
- La vérification complète tourne dans l'API, au démarrage puis toutes les 15 minutes, sous un verrou PostgreSQL qui
  évite deux vérifications simultanées. Écart à l'implémentation : rien à ajouter à la crontab du VPS.

## Site

- `admin/classement` : trois onglets, composants de filtres de la spec 078, choix multiple, entrée de menu avec pastille.
- `admin/demandes` : suppressions et retraits, selon les droits ; pastille et alerte des 7 jours sur le tableau de bord.
- Points : boutons d'écriture montrés au seul super-administrateur.
- Espace du membre : case retirée, état de la demande de suppression, changement d'établissement en attente. Mon Club
  Santé : « Retrait demandé », annulable. Journal : nouveaux libellés, et « La personne elle-même » au lieu
  d'« Automatique » pour les anciennes sorties volontaires.

## Dépendances

Aucune.

## Sécurité

Droits vérifiés dans l'API sur chaque ressource, 2FA pour les deux nouveaux droits, verrou et version sur chaque
décision. Lignes de `docs/SECURITY.md` et du PRD sur l'opposition et l'effacement réécrites, sans déclarer le point
juridique réglé.

## Tests

Points, droits et classements sont critiques : tests écrits avant le code. Un test par critère d'acceptation ; un test
par cause de sortie ; validations simultanées ; un test qui parcourt toutes les routes d'écriture des points avec un
collaborateur. Site : filtres, choix multiple, espaces du membre et de l'encadrant. Parcours au navigateur, téléphone et
ordinateur.

## Risques

- **Vérification arrêtée** : si l'API ne tourne plus, les causes liées au temps ne sont plus vues. L'écran affiche la
  date de la dernière vérification et alerte au-delà d'une heure.
- **Charge de travail** : une rentrée peut créer des centaines de demandes, d'où la décision par lots de 50.
- **Collaborateurs** qui gèrent les points aujourd'hui : ils perdent l'écriture à la mise à jour. Les prévenir.
- **Volume** : le classement joint une table de plus ; mesuré sur 50 000 élèves avant la livraison.

## Livraison

Trois lots testables séparément, mis en production ensemble pour ne pas laisser de trou entre deux règles.
