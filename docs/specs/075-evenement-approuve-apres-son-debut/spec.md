# 075 — Approuver un événement après son début

## Objectif

Un encadrant soumet un événement à venir ; la modération le relit parfois après l'heure de début (un créneau tôt le
matin, un week-end). Aujourd'hui l'API refuse alors de l'approuver (spec 041, « Approbation tardive ») et le seul
recours est de demander une fausse date à l'auteur. Une activité qui a vraiment eu lieu doit pouvoir paraître dans
l'agenda du club, parmi les événements passés.

## Comportement attendu

1. Dans la file de modération, un modérateur qui a le droit de l'agenda ouvre un événement dont le début est passé.
   La fiche le signale : « Cet événement a commencé le 15 décembre à 06 h 50 ».
2. Il clique « Approuver ». La confirmation dit : « L'événement a déjà commencé : il paraît dans l'agenda (parmi les
   événements passés une fois terminé), sans invitation aux membres du club. Un encadrant auteur reçoit ses
   points. »
3. Après l'approbation, l'événement est publié :
   - terminé, il paraît dans les « passés » de `/agenda` et de l'agenda du club ; en cours, il reste dans « à
     venir » jusqu'à sa fin, comme tout événement publié ;
   - aucune invitation n'est envoyée aux membres, aucun rappel non plus ;
   - l'auteur est prévenu de l'approbation et reçoit ses points comme pour toute approbation ;
   - un rapport d'activité du club peut s'y lier (spec 041).
4. Une **nouvelle version** d'un événement publié, approuvée après le début de l'événement, remplace la version en
   ligne sans prévenir les invités du changement de date ou de lieu.
5. Un événement retiré du site dont le début est passé se **republie** de la même façon (spec 074).

## Critères d'acceptation

- [ ] Étant donné un événement soumis dont le début est passé, quand un modérateur habilité l'approuve, alors il est
      publié, l'auteur encadrant reçoit ses points et aucun membre du club ne reçoit d'invitation.
- [ ] Étant donné ce même événement terminé, alors il figure dans les événements passés de l'agenda public, et pas
      dans « à venir ».
- [ ] Étant donné un événement commencé mais pas terminé, quand il est approuvé, alors il paraît dans « à venir »
      sans invitation.
- [ ] Étant donné un événement à venir, quand il est approuvé, alors les membres sont invités comme avant.
- [ ] Étant donné une nouvelle version approuvée après le début de l'événement, qui change sa date, alors aucun
      invité n'est prévenu du changement.
- [ ] Étant donné un événement retiré du site dont le début est passé, quand l'équipe le republie, alors il est de
      nouveau publié, sans invitation.
- [ ] Étant donné un événement dont le début est passé, alors la fiche de modération l'indique et le texte de
      confirmation annonce qu'il n'y aura pas d'invitation.

## Cas limites et erreurs

- **Soumission** : un événement qui commence dans le passé ne se soumet toujours pas (422, spec 041). Seule la
  modération tardive change : l'agenda reste un outil pour annoncer, le compte rendu d'une activité passe par le
  rapport d'activité.
- **Événement annulé entre-temps** : toujours refusé (409), comme aujourd'hui.
- **Club suspendu ou fermé, droit de l'agenda absent** : inchangé.
- **Points** : ceux d'une approbation ordinaire, crédités une seule fois (ADR-0004) ; aucun point pour une nouvelle
  version ni pour une republication.
- **Rappel de la veille** : il ne concerne que les événements du lendemain ; un événement déjà commencé n'en reçoit
  pas.
- **Fuseau** : « commencé » se juge à l'heure de Lomé saisie, convertie en UTC, comme aujourd'hui.
- **Report d'un événement approuvé tard** : personne n'avait été invité. Une nouvelle version à une date à venir,
  approuvée, invite les membres (une invitation, pas un avis de changement). La règle vaut pour toute copie publique
  déjà commencée reportée à une date à venir, même si les membres avaient été invités à la date d'origine.
- **Annulation d'un événement en cours approuvé tard** : les membres qui n'ont pas décliné sont prévenus de
  l'annulation, sans avoir été invités. Accepté : le message reste exact.
- **Date avancée, approuvée après le nouveau début** : les invités ne sont pas prévenus du changement (critère 5) ;
  ceux qui avaient répondu gardent l'ancienne date en tête. Accepté : l'événement a eu lieu, rien ne reste à faire.

## Points d'attention

- L'auteur d'un événement passé ne peut plus en corriger une coquille : la soumission refuse un début passé
  (spec 041). Il passe par l'équipe, qui peut retirer l'événement du site.
- La ligne « a commencé » et le texte de confirmation se calculent à l'ouverture de la fiche ; le serveur juge à
  l'instant de la décision.

## Hors périmètre

- Soumettre un événement déjà passé (déclarer une activité après coup).
- Les événements de l'équipe (spec 041), publiés sans passer par la file.
- Signaler dans la file les événements qui commencent bientôt.

## Questions ouvertes

Aucune : tranchée le 2026-12-15 (publier l'événement dans les passés, sans invitation, avec les points de
l'auteur).
