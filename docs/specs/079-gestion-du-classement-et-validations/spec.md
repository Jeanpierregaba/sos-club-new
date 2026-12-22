# 079 — Gestion du classement et validations des départs

## Objectif

Aujourd'hui, une personne disparaît du classement sans que personne ne l'ait décidé : case cochée dans son espace,
affiliation retirée, compte supprimé ou suspendu, fiche incomplète, club passé hors service. Le porteur du projet veut
que **rien ne fasse sortir quelqu'un du classement, ni baisser ses points, sans la validation d'un
super-administrateur**, et que les suppressions de compte et les retraits d'affiliation soient validés avant de prendre
effet.

Décisions du porteur du projet (2026-12-21) :

- les **gains** continuent de monter tout seuls ; seules les sorties et les baisses attendent ;
- la case « Ne pas apparaître dans les classements publics » disparaît. L'opposition se demande **par écrit** à
  l'équipe, et un super-administrateur masque la personne. **Tous ceux qui avaient coché la case sont réaffichés** ;
- une demande de suppression laisse le compte **normal jusqu'à la décision** ; validée, elle ouvre les 30 jours pour
  changer d'avis ; refusée, elle porte un motif envoyé au membre ;
- un élève qui change d'établissement reste dans son club jusqu'à la validation, comme pour un retrait.

## Qui peut quoi

| Action                                                                       | Qui                                                       |
| ---------------------------------------------------------------------------- | --------------------------------------------------------- |
| Sortir, maintenir, masquer, réafficher ; valider une baisse de points        | Super-administrateur seulement, jamais délégable          |
| Corriger ou annuler des points, barème, semestres, années, clôtures          | Super-administrateur seulement (aujourd'hui délégable)    |
| Lire le registre, les classements et les clôtures                            | « Points et classements : consulter », comme aujourd'hui  |
| Valider ou refuser une suppression de compte                                 | Super-administrateur, ou droit « Suppressions de compte » |
| Valider ou refuser un retrait d'affiliation ou un changement d'établissement | Super-administrateur, ou droit « Retraits d'affiliation » |

Les deux nouveaux droits exigent la double authentification. Aucun rôle ne les reçoit d'office.

## Comportement attendu

**Le classement garde sa place à chacun**

1. Une personne ou un club entre au classement tout seul, dès qu'il remplit les conditions actuelles, et y monte avec
   ses gains.
2. S'il ne remplit plus les conditions, quelle qu'en soit la cause, il **reste affiché** avec ses points, son club et
   sa DRE du moment. Une « sortie à valider » apparaît dans le module, avec la cause.
3. Le super-administrateur valide la sortie, ou maintient la personne avec un motif. Si la cause disparaît d'elle-même
   (fiche complétée, club revenu en service), la demande se ferme seule, sans effet.

**Une baisse de points attend aussi**

1. Retirer un partage, révoquer un certificat ou corriger la finale du championnat garde son effet immédiat (partage
   retiré, certificat révoqué, champion changé), mais les points ne baissent qu'après validation.
2. Fait par un super-administrateur, le même geste vaut validation : la baisse est immédiate.

**Module « Classement » (menu de l'administration, super-administrateur seulement)**

1. Une pastille compte les sorties et les baisses à valider.
2. Trois onglets : **Classement** (élèves, encadrants, clubs), **À valider**, **Décisions** (l'historique).
3. Sur une ligne : corriger les points, masquer du classement public ou réafficher, sortir ou remettre, ouvrir la
   fiche et le registre. Chaque geste demande un motif et va au journal.
4. Dans « À valider », on décide une demande, ou jusqu'à 50 cochées d'un coup avec le même motif. Chaque demande
   montre l'effet : rang et points avant, puis après.
5. Filtres en pastilles, gardés dans l'adresse de la page : recherche (nom, pseudonyme, identifiant, club,
   établissement, sans accents), catégorie, période, DRE, IESG, établissement, club, état (classé, sortie à valider,
   maintenu, masqué, sorti), cause, points de/à, rang de/à, dates. Tri par rang, points, nom ou date, inversable.

**Suppression de compte**

1. Le membre demande la suppression avec son mot de passe. Il lit : « Ta demande est envoyée à l'équipe. Ton compte
   reste ouvert en attendant. » Il peut retirer sa demande.
2. Validée : les 30 jours actuels commencent, le membre est prévenu et déconnecté. Il peut toujours « Garder mon
   compte ». Le 30e jour, le compte est effacé.
3. Refusée : le motif, obligatoire, est envoyé au membre. Il peut refaire une demande.
4. « Effacer le compte » depuis la fiche d'un inscrit : immédiat pour qui a le droit de valider ; pour les autres
   collaborateurs, cela crée une demande.
5. Une demande en attente depuis plus de 7 jours passe en rouge, en tête de liste et sur le tableau de bord.

**Retrait d'affiliation et changement d'établissement**

1. L'encadrant (ou un collaborateur sans le droit) retire un élève avec un motif : l'élève **reste membre**, et sa
   ligne montre « Retrait demandé ». Le demandeur peut annuler.
2. Validé : l'élève quitte le club et reçoit le motif, comme aujourd'hui. Refusé : le demandeur reçoit la raison.
   L'élève n'est prévenu que d'un retrait validé.
3. Un élève affilié qui change d'établissement garde l'ancien jusqu'à la validation ; ses autres changements de profil
   s'enregistrent tout de suite.
4. Un collaborateur de DRE habilité ne voit et ne décide que les demandes de sa DRE.

**Un seul geste pour le super-administrateur** : quand il valide une suppression ou un retrait, une case « Sortir aussi
du classement », cochée d'avance, règle les deux. Si un collaborateur habilité valide, la sortie du classement attend
toujours un super-administrateur.

## Critères d'acceptation

- [ ] Étant donné un élève classé, quand son affiliation prend fin, son compte est suspendu, sa fiche passe en retard ou
      son club sort de service, alors il garde sa place et ses points au classement public, et une seule sortie à
      valider existe, avec la cause.
- [ ] Même garantie pour un encadrant (changement d'établissement, désistement) et pour un club (hors service, dissous).
- [ ] Sortie validée : il disparaît des classements DRE et national. Maintenue : il reste et la même cause ne revient
      pas. Cause disparue : la demande se ferme seule.
- [ ] Un gain ordinaire monte sans validation ; un nouvel élève classable apparaît sans validation.
- [ ] Partage retiré, certificat révoqué ou finale corrigée par un collaborateur : les points ne changent pas avant la
      validation, et ne baissent qu'une fois après, même sous deux validations simultanées.
- [ ] Toute écriture sur les points et les classements répond 403 à un collaborateur, même avec l'ancien droit
      « Points et classements : modifier ».
- [ ] La case d'opposition et sa route n'existent plus ; après la mise à jour, plus personne n'est masqué ; chaque
      personne réaffichée reçoit une notification qui explique comment s'opposer par écrit.
- [ ] Une personne masquée par un super-administrateur disparaît des classements publics, garde ses points et voit son
      rang ; la page publique ne dit pas qu'elle est masquée.
- [ ] Demande de suppression : compte, sessions, club et classement inchangés jusqu'à la décision ; validée, l'échéance
      est à J+30 ; refusée sans motif : 422.
- [ ] Retrait demandé : l'élève reste membre et compte dans son club jusqu'à la décision ; validé, il est retiré et
      prévenu ; hors de la DRE du collaborateur : 404 ; sans le droit : 403.
- [ ] Chaque filtre, seul et combiné, renvoie les bonnes lignes ; l'adresse de la page les restitue.
- [ ] Chaque décision est journalisée avec son auteur, son motif et l'effet.
- [ ] Aucune réponse publique ne montre de nom complet d'élève, d'identifiant ou de cause de sortie.

## Cas limites et erreurs

- **Effacement avant la décision de sortie** : l'effacement légal n'attend pas. La place reste, signée « Ancien
  membre », sans club, jusqu'à la décision du super-administrateur.
- Deux demandes pour la même personne : une seule en cours par type ; la seconde renvoie la première.
- Deux décisions simultanées : la seconde reçoit « Cette demande a déjà été traitée ».
- Président du club : retrait, suppression et changement d'établissement restent refusés tant qu'il préside.
- Établissement demandé désactivé ou fusionné pendant l'attente : la fusion suit ; désactivé, la validation est refusée
  avec un message.
- Demande de retrait en cours et suppression validée : la seconde ferme la première.
- Personne revenue après une sortie validée (nouvelle affiliation) : elle rentre au classement toute seule.
- Personne sortie par décision du super-administrateur, sans autre cause : elle ne revient que s'il la remet.
- Nouveau semestre : le classement du semestre repart de zéro pour tous ; ce n'est pas une baisse à valider.
- Clôture : le gel photographie le classement tel qu'il est affiché, personnes maintenues comprises. Les sorties encore
  à valider sont signalées avant le gel.
- Suppressions déjà en cours (30 jours commencés avant la mise à jour) : elles suivent leur cours ; la date promise au
  membre est tenue.
- Aucun super-administrateur disponible : les demandes attendent, rien ne se perd.

## Hors périmètre

- Valider les gains un par un, ou publier le classement par photos successives.
- Le classement interne d'un club : il suit ses membres actuels.
- La validation d'un encadrant qui change d'établissement (spec 077) et le désistement confirmé par l'équipe : déjà
  décidés par l'équipe. Seule leur sortie du classement attend désormais.
- La vérification de l'identité d'un parent qui écrit : procédure de l'équipe.

## Risques à accepter

- **Droit d'opposition (loi n° 2019-014)** : réafficher d'office des personnes, souvent mineures, qui s'étaient opposées
  va contre un choix qu'elles avaient exprimé. À faire confirmer par le juriste **avant** la mise en production. La
  notification et la demande écrite réduisent le risque sans l'annuler.
- **Droit à l'effacement** : la validation ne doit pas devenir un blocage. Un refus devrait rester rare (demande faite
  par quelqu'un d'autre, par exemple) ; le délai légal de réponse est à confirmer avec le juriste.
- **Fraude** : un compte suspendu reste affiché tant qu'un super-administrateur n'a pas validé sa sortie.

## Questions ouvertes

Aucune question bloquante ; les deux points à voir avec le juriste sont ci-dessus.
