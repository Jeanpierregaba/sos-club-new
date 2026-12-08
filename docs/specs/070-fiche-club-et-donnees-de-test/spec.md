# 070 — Fiche complète d'un club et retrait des données de test

## Objectif

Deux besoins, autour de la carte des clubs :

1. **Des chiffres justes.** La production contient des données de test venues de la préproduction : le club de
   l'établissement CEG Agoè-Logopé (renommé « Club Santé Préprod »), ses comptes de test (`preprod.*`) et ses
   22 figurants « [Test] » (`figurant.preprod.*`). Ils faussent les chiffres de la carte, le podium et les
   classements. Le règlement l'interdit (`docs/RULES.md` : « comptes de test seulement en préproduction, jamais en
   production »).
2. **Une fiche de club qui montre la vie du club.** En cliquant sur un club en constitution ou validé, on voit sa
   description, ses points, ses encadrants, ses activités, ses articles et ses forums. Les membres connectés du club
   voient aussi la liste des membres (nom, prénom, classe) et le bureau.

## Comportement attendu

### A. Retrait des données de test en production

1. Une commande, lancée sur le VPS par l'équipe technique (l'agent ne se connecte jamais à la base de production),
   retire les données de test : `python -m app.retirer_donnees_de_test`.
2. Sans option, elle **n'écrit rien** : elle affiche ce qu'elle a trouvé (comptes, rôles, clubs touchés, points en
   jeu). Avec `--appliquer`, elle fait le retrait en une transaction et affiche le bilan.
3. Sont visés, et seulement eux, les comptes de `app.seed_preprod` :
   - ses quatre identifiants exacts (`preprod.admin`, `preprod.encadreur`, `preprod.eleve`, `preprod.president`) ;
   - ses figurants (`figurant.preprod.encadreurN`, `figurant.preprod.eleveNN`).

   Un compte réel n'est jamais touché, même du même établissement. Un identifiant voisin, comme `preprod.eleve2`,
   n'est pas visé non plus : élèves et encadrants choisissent leur identifiant.
   Le club vidé perd aussi ses points collectifs (ses lignes sans utilisateur, gagnées par des comptes de test) et
   les axes choisis par le seed. Les gains personnels d'un vrai membre parti du club restent les siens.

4. Pour chaque compte visé :
   - ses points sont annulés par des lignes négatives du journal (`points.annuler`, motif « Données de test
     retirées ») : le score des clubs et les classements des périodes ouvertes ne les comptent plus, le registre
     n'est pas réécrit (ADR-0004). Un classement déjà clôturé reste figé : il garde ces comptes, sous le nom
     « Ancien membre » ;
   - le compte est effacé comme un effacement par l'équipe (spec 063) : affiliations et rattachements clos, poste du
     bureau libéré, sessions coupées, données personnelles réécrites ;
   - le compte de test de l'équipe (`preprod.admin`) est révoqué et sa double authentification retirée.
5. Le club de test est recalculé sans ses membres de test. S'il porte encore le nom « Club Santé Préprod » ou la
   description du seed, il reprend son nom par défaut (« Club Santé — CEG Agoè-Logopé ») et perd cette description.
   S'il n'a plus aucun membre réel, il redevient « en constitution » ; l'établissement reste disponible pour un vrai
   club.
6. Relancée, la commande ne trouve plus rien et le dit.
7. Elle refuse de tourner en préproduction et en local, où ces comptes sont voulus, sauf avec `--forcer` (pour les
   tests).

### B. Fiche d'un club

La fiche (`/clubs/<id>`, ouverte depuis la carte, l'annuaire ou le podium) vaut pour un club en constitution ou en
service (actif, en régularisation), comme aujourd'hui. Pour un club suspendu, rien ne change.

**Pour tout le monde** (visiteur non connecté compris) :

1. **Présentation** : nom, établissement, IESG et DRE, statut, date d'activation, description, axes (comme
   aujourd'hui).
2. **Chiffres** : le total des points du club (depuis sa création, la somme de ses parts : ADR-0012), le nombre de
   membres et le nombre d'encadrants.
3. **Encadrants** : prénom, nom et fonction de chaque encadrant rattaché. Ce sont des adultes : leur nom est public
   (décision du 2026-12-08).
4. **Activités** : les événements du club dans l'agenda, à venir puis passés (les 6 plus récents de chaque côté), avec
   un lien vers l'agenda filtré sur le club.
5. **Articles** : les dernières actualités publiées du club (comme aujourd'hui).
6. **Forums** : les forums publics du club en ligne, ouverts d'abord puis clos, avec leur nombre de messages, et un
   lien vers chacun.

**Pour les membres connectés du club** — ses élèves affiliés, son président, ses encadrants rattachés — et pour les
collaborateurs de l'équipe qui ont le droit « Clubs : consulter » sur sa DRE :

7. **Bureau** : le président et chaque poste pourvu (vice-président, secrétaire…), avec le prénom, le nom et la classe
   de l'élève qui l'occupe.
8. **Membres** : la liste des élèves affiliés, par ordre alphabétique de nom : prénom, nom, classe, et le poste s'il en
   a un. Ce sont les élèves comptés par le chiffre public « Membres » : affiliation confirmée, compte actif, hors
   anciens élèves (spec 034).
9. **Forums privés** du club, en plus des publics, avec un lien.

Un visiteur ou un utilisateur connecté qui n'est pas membre voit à la place une phrase : « La liste des membres et
le bureau ne sont visibles que des membres du club. » Un élève ou un encadrant d'un autre club ne voit rien de plus
qu'un visiteur.

## Critères d'acceptation

### A. Retrait des données de test

- [ ] Sans `--appliquer`, la commande n'écrit rien en base et liste les comptes trouvés.
- [ ] Avec `--appliquer`, chaque compte `preprod.*` et `figurant.preprod.*` est effacé ou révoqué, et un compte réel
      du même établissement reste intact (affiliation, points, poste).
- [ ] Le score du club de test et les totaux des comptes retirés sont à zéro ; le journal `mouvement_points` garde
      les lignes d'origine et une annulation pour chacune.
- [ ] Le club de test reprend son nom par défaut et redevient « en constitution » s'il n'a plus de membre réel.
- [ ] La carte des clubs ne compte plus ni le club de test comme actif, ni ses membres de test.
- [ ] Une seconde exécution ne trouve rien. En préproduction, sans `--forcer`, la commande refuse.

### B. Fiche d'un club

- [ ] Un visiteur voit la description, le total des points, le nombre de membres et d'encadrants, le nom des
      encadrants, les événements du club, ses actualités et ses forums publics, et aucune donnée d'élève (ni nom, ni
      prénom, ni classe, ni pseudonyme).
- [ ] Un élève affilié au club, le président et un encadrant rattaché voient en plus le bureau et la liste des
      membres avec prénom, nom et classe, et les forums privés du club.
- [ ] Un élève d'un autre club, un encadrant d'un autre club et un visiteur reçoivent un refus de l'API pour la liste
      des membres, sans indication de son contenu.
- [ ] Un collaborateur avec « Clubs : consulter » sur la DRE du club voit la liste ; hors de sa DRE, il est refusé.
- [ ] Un élève dont l'affiliation est en attente de confirmation ne voit pas la liste.
- [ ] La fiche d'un club en constitution et celle d'un club actif s'affichent ; un club refusé ou inconnu donne la
      page « club introuvable ».
- [ ] La fiche reste lisible en anglais et en allemand (textes de la page traduits, contenu du club en français).

## Cas limites et erreurs

- **Club sans encadrant, sans événement, sans article ou sans forum** : chaque bloc affiche une phrase courte
  (« Pas encore d'événement »…), jamais un bloc vide.
- **Club sans point** : « 0 point ».
- **Bureau incomplet** : seuls les postes pourvus apparaissent ; sans président, le bloc le dit.
- **Élève effacé ou en cours d'effacement (spec 063)** : il n'apparaît pas dans la liste.
- **Élève qui a quitté le club** : il n'apparaît plus, même s'il a gardé des points pour le club.
- **API indisponible pour la partie membres** : la fiche publique s'affiche, le bloc des membres affiche « Liste
  indisponible pour l'instant ».
- **Commande de retrait interrompue** : tout se fait en une transaction ; rien n'est écrit à moitié.
- **Compte de test président du club** : la présidence est retirée avant l'effacement (la règle de la spec 063 qui
  bloque l'effacement d'un président est levée pour la commande).
- **Compte de test auteur de contenus** (articles, commentaires, forums) : les contenus restent, signés « Ancien
  membre », comme pour tout effacement. S'ils doivent disparaître, l'équipe les retire depuis la modération.

## Hors périmètre

- Les rapports d'activité des encadrants : ils restent dans l'espace de l'encadrant et l'admin.
- Les pseudonymes des élèves sur la fiche publique : aucun élève n'y apparaît.
- Modifier la description ou le bureau depuis la fiche : cela reste dans « Mon club » et « Mon Club Santé ».
- Un nettoyage générique de toutes les données fictives : la commande ne vise que les comptes de `app.seed_preprod`.

## Questions ouvertes

Aucune. Tranché le 2026-12-08 :

- retrait par une commande lancée sur le VPS, avec une étape à blanc ;
- toutes les données de test du club : comptes `preprod.*`, figurants et compte de l'équipe de test ;
- nom, prénom et classe des élèves visibles de tous les membres connectés du club, de ses encadrants et de l'équipe
  habilitée ; jamais du public (ADR-0022, qui amende `docs/RULES.md`) ;
- les encadrants apparaissent sous leur nom complet, en public.

Hypothèse à confirmer à la relecture : « activités » = les événements du club dans l'agenda.
