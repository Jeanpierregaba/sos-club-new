# 072 — Bureau du club à 21 postes

## Objectif

Le bureau d'un Club Santé compte 21 élèves : le président et 20 postes. Les encadrants du club les attribuent
depuis « Mon Club Santé ». Avant cette spec, le bureau comptait le président et 7 postes (spec 053, ADR-0016).

## Comportement attendu

1. Les 21 postes, dans cet ordre :
   - Président/e (inchangé : `club.president_id`, désigné comme aujourd'hui) ;
   - Vice-président/e ;
   - Secrétaire général/e, Secrétaire général/e adjoint/e ;
   - Trésorier/e général/e, Trésorier/e général/e adjoint/e ;
   - pour chacun des 7 axes : Coordonnateur/trice de l'axe, Coordonnateur/trice adjoint/e de l'axe ;
   - Conseiller/e (sans adjoint).
2. L'intitulé d'un poste coordonnateur porte le numéro et le nom de l'axe : « Coordonnatrice Axe 1 · <nom de l'axe> ».
   Le numéro est l'ordre de l'axe dans le référentiel. Les 7 axes sont toujours proposés, quels que soient les axes
   choisis par le club.
3. L'intitulé s'accorde au sexe de l'élève qui occupe le poste : « Présidente », « Trésorier général adjoint ».
   Un poste libre, ou un élève dont le sexe n'est pas renseigné, prend la forme « Président/e ». L'accord vaut à
   l'écran (espace encadrant, espace élève, section « Membres et bureau » de la fiche du club) et dans les
   notifications.
4. L'encadrant attribue, change ou libère chaque poste comme aujourd'hui. Les règles restent celles de la spec 053 :
   un élève confirmé, au compte actif, a un seul poste ; le président n'en a pas d'autre ; attribuer un poste occupé
   remplace son titulaire, qui est prévenu.
5. Dans l'espace encadrant, la liste est rangée en trois groupes : Direction (vice-président à trésorier général
   adjoint), Coordination des axes (par axe : coordonnateur puis adjoint), Conseil.
6. Les anciens postes « Chargé de communication » et « Chargé de l'organisation » disparaissent. À la mise en
   service, leurs titulaires redeviennent simples membres et reçoivent une notification. L'historique du bureau
   garde ces lignes. Ces deux postes ne s'attribuent plus.

## Critères d'acceptation

- [ ] Étant donné un encadrant du club, quand il ouvre « Mon Club Santé », alors il voit le président et les 20
      postes, dans l'ordre et les groupes ci-dessus, chaque coordonnateur avec le numéro et le nom de son axe.
- [ ] Étant donné un élève confirmé, quand l'encadrant lui attribue « coordonnateur adjoint de l'axe 3 », alors
      l'élève reçoit une notification « Tu es Coordonnatrice adjointe Axe 3 · … de <club> » (accordée à son sexe).
- [ ] Étant donné une élève au poste de trésorière générale, quand un membre du club ouvre la fiche du club, alors
      la section « Membres et bureau » affiche « Trésorière générale ».
- [ ] Étant donné un élève sans sexe renseigné, alors son poste s'affiche à la forme « /e ».
- [ ] Étant donné une demande d'attribution de « communication » ou « organisation », alors l'API refuse (422).
- [ ] Étant donné un club où un élève était chargé de communication, quand la migration passe, alors son poste est
      retiré, il reçoit une notification, et la ligne reste dans l'historique.
- [ ] Les règles de la spec 053 restent vraies pour les nouveaux postes (un poste par élève, président exclu,
      remplacement prévenu, droits de l'encadrant seulement).

## Cas limites et erreurs

- Axe absent du référentiel pour un numéro (ordre manquant) ou axe désactivé : l'intitulé garde « Axe N », sans nom.
- Deux encadrants attribuent le même poste en même temps : le verrou du club les fait se suivre (inchangé).
- Élève qui change de sexe sur sa fiche : l'intitulé suit, rien n'est stocké en dur.
- Élève qui quitte le club : son poste se libère comme aujourd'hui.
- Migration rejouée ou annulée : le retrait des anciens postes ne se refait pas ; l'annulation ne réattribue pas.

## Hors périmètre

- Les droits liés à un poste : un poste reste un titre, sans pouvoir dans l'espace du club (seul le président gère).
- Une durée de mandat ou des élections.
- La traduction des intitulés en anglais et en allemand : les espaces connectés restent en français (ADR-0015). Sur la
  fiche du club traduite (`/en/clubs/…`), la section « Le bureau » porte la mention `<ContenuEnFrancais />`.

## Questions ouvertes

Aucune (tranchées le 2026-12-09 : 21 au total, conseiller sans adjoint ; anciens postes retirés, titulaires
prévenus ; intitulés accordés au sexe ; les 7 axes, avec leur nom).
