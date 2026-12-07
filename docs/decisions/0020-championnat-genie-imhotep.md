# 0020 — Championnat Génie Imhotep : inscriptions et résultats hors de la modération

- **Statut** : Accepté (spec 068, implémentée le 2026-12-07)
- **Date** : 2026-12-07

## Contexte

Le Championnat national Génie Imhotep oppose les Clubs Santé. Chaque club s'inscrit avec une fiche officielle : chef
d'établissement, 6 titulaires, jusqu'à 6 remplaçants et jusqu'à 3 encadrants, avec leurs contacts. L'équipe valide
les inscriptions, puis, après la clôture des inscriptions et le coup d'envoi, les DRE et l'équipe nationale saisissent
les rencontres de 5 phases. Le palmarès de la 1re
édition est déjà écrit en dur dans le site.

La fiche contient des noms et des contacts d'élèves mineurs, qui ne doivent jamais être publics (`docs/RULES.md`).

## Options envisagées

1. **Passer l'inscription par le moteur de modération** (comme une fiche de club) : on réutilise la file et les
   décisions, mais une inscription n'a ni version publiée ni contenu public, et ses données nominatives se
   mélangeraient aux contenus.
2. **Un domaine à part, avec ses tables et ses droits** (retenu) : la fiche est une donnée administrative, lue par le
   club et les collaborateurs habilités ; les résultats sont saisis par l'équipe, sans relecture.
3. **Un formulaire libre envoyé par e-mail** : rien à construire, mais aucune vérification (élève membre du club,
   doublons entre clubs), et des données de mineurs dans des boîtes mail.

## Décision

Option 2. Un domaine `genie_imhotep`, un module de droits « Championnat Génie Imhotep » (consulter, créer, modifier,
approuver, exporter ; consulter, approuver et exporter sous double authentification), et le périmètre DRE pour les
inscriptions et les 4 premières phases.

- Les élèves sont choisis parmi les membres du club : nom, prénoms et classe sont lus depuis leur compte, jamais
  recopiés.
- Le contact de l'élève est facultatif. Il n'est lu que par les encadrants du club et les collaborateurs habilités,
  jamais public ; il n'ouvre aucun moyen de contacter l'élève depuis le site (`docs/RULES.md`).
- Le public ne voit que les clubs validés, les rencontres, le champion, et les primés par leur pseudonyme.
- Le club champion reçoit +200 points par le journal des points (ADR-0004).
- La 1re édition reste en données figées dans le site ; les suivantes viennent de l'API.

## Conséquences

- Une table de plus contient des données de mineurs : à déclarer à l'IPDCP et à faire valider par le juriste avec la
  fiche d'adhésion (Q8, Q9), avant toute donnée réelle.
- Les résultats sont publiés sans relecture : celui qui saisit est habilité, chaque saisie est journalisée, et une
  correction reste possible jusqu'à la clôture de l'édition.
- Le format (liste des phases) est dans le code : en changer demande une spec.
- Deux sources pour le palmarès public (figée pour 2025-2026, API ensuite) : les pages choisissent selon l'édition.
