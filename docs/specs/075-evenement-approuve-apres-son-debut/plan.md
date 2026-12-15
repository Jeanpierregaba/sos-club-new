# Plan — 075

Sans migration.

## API

- `backend/app/agenda/service.py`, `recopier` (crochet `a_chaque_approbation` du type `evenement`) :
  - le refus « Cet événement commence dans le passé » disparaît ; le refus d'un événement annulé reste ;
  - `commence = a_lome(champs.debut) <= now` : si l'événement a commencé, ni invitations (première approbation) ni
    avis de changement aux invités (nouvelle version). Le reste (copie publique, `publie = True`) est inchangé ;
  - si la copie publique avait déjà commencé et que la version approuvée est à venir (`reporte`), les membres
    sont invités comme à une première approbation ;
  - les points et l'avis à l'auteur passent par `decisions.mettre_en_ligne`, inchangés.
- `ApercuModeration` n'a pas besoin de champ : la fiche lit `debut` dans les champs de la version affichée.

## Site

- `src/routes/_connecte/admin/moderation.tsx` :
  - un événement dont `debut` (heure de Lomé) est passé montre une ligne « Cet événement a commencé le … » ;
  - le texte de confirmation d'approbation (première version ou nouvelle version) d'un tel événement annonce
    l'absence d'invitation ou d'avis aux invités ; celui de la republication ne promet déjà aucune invitation ;
  - la date se lit avec `aCommence(debut, maintenant)` et s'écrit avec `momentEvenement(iso)` (`src/lib/agenda.ts`),
    la première testée.

## Tests

- `backend/tests/test_agenda_club.py` : approbation d'un événement passé (publié, points, aucune invitation, dans les
  passés publics), d'un événement en cours (dans « à venir »), d'une nouvelle version tardive (aucun avis de
  changement), republication d'un événement passé retiré ; un événement à venir invite toujours.
  Le début se place dans le passé en base, après la soumission (la soumission refuse une date passée).
- `src/lib/agenda.test.ts` : `aCommence`.

## Documentation

- Spec 041 : le cas limite « Approbation tardive » renvoie à la 075.
- Spec 074 : le cas limite « Événement dont la date est passée » ne s'applique plus.
- TASKS.md.
