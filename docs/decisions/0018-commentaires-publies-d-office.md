# 0018 — Commentaires des articles publiés d'office, retirés après coup

- **Statut** : Accepté
- **Date** : 2026-12-02

## Contexte

Depuis la spec 025, un commentaire d'élève ou d'encadreur attend l'approbation d'un modérateur avant de paraître,
suivant la règle « rien de public sans modération » (AGENTS.md, SECURITY.md). La file mélange articles, actualités,
fiches et commentaires ; un échange sous un article attend parfois des heures. Le porteur du projet demande que les
commentaires paraissent aussitôt. La plateforme accueille surtout des mineurs.

## Options envisagées

1. **Garder la prémodération** : la plus protectrice, mais les échanges sous les articles restent morts.
2. **Publier d'office ceux des encadreurs seulement** : les élèves attendent toujours.
3. **Publier d'office tous les commentaires, avec garde-fous à l'envoi et retrait par l'équipe** : échanges
   vivants ; un commentaire déplacé peut être lu avant son retrait.

## Décision

Le porteur du projet a retenu l'option 3, le 2026-12-02.

## Conséquences

- **Amende la règle « rien de public sans modération »** pour les seuls commentaires d'articles. Articles,
  actualités, fiches de club, partages et messages de forums publics restent prémodérés.
- Garde-fous obligatoires : texte seul, rendu sans HTML ni lien ; numéros, e-mails, liens et identifiants de réseaux
  refusés à l'envoi (le filtre des forums, ADR-0017) ; signature par pseudonyme pour un élève ; 20 envois par jour ;
  retrait par un collaborateur ayant « Modération : Supprimer », avec motif, notification de l'auteur et journal ;
  un commentaire retiré est conservé.
- Risque accepté : un commentaire blessant reste visible jusqu'à son retrait. Le signalement par les lecteurs
  (non prévu dans la spec 062) le réduirait.
- Visiteurs (spec 065, 2026-12-04) : un visiteur au compte confirmé commente aussi, sans points, signé
  « Prénom I. · Visiteur ». Souvent un adulte inconnu de l'équipe : la limite de 20 envois par jour et le refus des
  coordonnées sont ses garde-fous principaux ; sans DRE, son commentaire ne se retire que depuis l'équipe nationale.
- Partages (spec 078, 2026-12-21) : ils sont à leur tour validés d'office, sans rien publier sur le site
  ([ADR-0023](0023-partages-valides-d-office.md)). Les commentaires ne se comptent plus comme contenus à modérer.
