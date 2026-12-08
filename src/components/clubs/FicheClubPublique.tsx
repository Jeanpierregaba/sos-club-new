// Les blocs publics de la fiche d'un club (spec 070) : chiffres, encadrants, activités et forums. Aucune donnée
// d'élève ici : la liste des membres vit dans `MembresEtBureau`, chargée pour le seul cercle du club (ADR-0022).
import { Link } from "@tanstack/react-router";
import { CalendarDays, MessagesSquare, UserRound } from "lucide-react";

import { ContenuEnFrancais } from "@/components/ContenuEnFrancais";
import type { ClubFiche, EvenementPublic, Fonction, ForumResume } from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";
import { nomFonction } from "@/lib/fonctions";
import { nombreMessages } from "@/lib/forums";
import { pointsDuClub } from "@/lib/clubs";
import { m } from "@/paraglide/messages.js";

export function ChiffresDuClub({ club }: { club: ClubFiche }) {
  const chiffres = [
    { valeur: pointsDuClub(club.points), libelle: m.club_chiffres_points() },
    { valeur: String(club.nombre_membres), libelle: m.club_chiffres_membres() },
    { valeur: String(club.nombre_encadreurs), libelle: m.club_chiffres_encadrants() },
  ];
  return (
    <dl className="grid grid-cols-3 gap-3">
      {chiffres.map((c) => (
        <div
          key={c.libelle}
          className="rounded-2xl bg-mist-soft px-3 py-4 text-center ring-1 ring-border md:py-5"
        >
          <dd className="font-display text-3xl leading-none text-logo-blue md:text-4xl">
            {c.valeur}
          </dd>
          <dt className="mt-2 text-xs font-bold uppercase tracking-wide text-muted-foreground md:text-sm">
            {c.libelle}
          </dt>
        </div>
      ))}
    </dl>
  );
}

export function EncadrantsDuClub({ encadreurs }: { encadreurs: ClubFiche["encadreurs"] }) {
  return (
    <>
      <h3 className="mt-8 text-lg font-extrabold text-ink">{m.club_encadrants()}</h3>
      {encadreurs.length === 0 ? (
        <p className="mt-2 font-medium text-muted-foreground">{m.club_encadrants_aucun()}</p>
      ) : (
        <ul className="mt-3 grid gap-3 sm:grid-cols-2">
          {encadreurs.map((e, i) => (
            <li
              key={`${e.nom}-${e.prenom}-${i}`}
              className="flex items-center gap-3 rounded-2xl bg-mist-soft p-4 ring-1 ring-border"
            >
              <span className="grid size-10 shrink-0 place-items-center rounded-full bg-white text-logo-blue ring-1 ring-border">
                <UserRound aria-hidden className="size-5" />
              </span>
              <span>
                <span className="block font-bold text-ink">
                  {e.prenom} {e.nom}
                </span>
                <span className="block text-sm font-medium text-muted-foreground">
                  {nomFonction(e.fonction as Fonction)}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function CarteActivite({ evenement }: { evenement: EvenementPublic }) {
  return (
    <li>
      <Link
        to="/agenda/$id"
        params={{ id: evenement.id }}
        className="block h-full rounded-2xl bg-mist-soft p-4 ring-1 ring-border transition hover:ring-logo-blue/40"
      >
        <p className="flex flex-wrap items-center gap-2 text-xs font-bold text-muted-foreground">
          <CalendarDays aria-hidden className="size-4" /> {dateCourte(evenement.debut)}
          {evenement.annule && (
            <span className="rounded-full bg-destructive/10 px-2 py-0.5 text-destructive">
              {m.agenda_annule()}
            </span>
          )}
        </p>
        <p className="mt-1 font-display text-lg leading-tight text-ink">{evenement.titre}</p>
        <p className="mt-1 text-sm text-ink/70">
          {evenement.en_ligne ? m.agenda_en_ligne() : evenement.lieu}
        </p>
      </Link>
    </li>
  );
}

export function ActivitesDuClub({ club }: { club: ClubFiche }) {
  const { evenements_a_venir: aVenir, evenements_passes: passes } = club;
  const groupes = [
    { titre: m.club_activites_a_venir(), evenements: aVenir },
    { titre: m.club_activites_passees(), evenements: passes },
  ].filter((g) => g.evenements.length > 0);
  return (
    <>
      <h3 className="mt-8 text-lg font-extrabold text-ink">{m.club_activites()}</h3>
      {groupes.length === 0 ? (
        <p className="mt-2 font-medium text-muted-foreground">{m.club_activites_aucune()}</p>
      ) : (
        <>
          {groupes.map((g) => (
            <div key={g.titre} className="mt-3">
              <p className="text-sm font-bold text-logo-blue">{g.titre}</p>
              <ul className="mt-2 grid gap-3 sm:grid-cols-2">
                {g.evenements.map((e) => (
                  <CarteActivite key={e.id} evenement={e} />
                ))}
              </ul>
            </div>
          ))}
          <ContenuEnFrancais className="mt-2" />
          <Link
            to="/agenda"
            search={{ club: club.id }}
            className="mt-3 inline-flex text-sm font-bold text-logo-blue hover:underline"
          >
            {m.club_activites_agenda()}
          </Link>
        </>
      )}
    </>
  );
}

/** Une liste de forums : publics vers `/forums/$id`, privés vers l'espace du club. */
export function ListeForums({
  forums,
  prives = false,
}: {
  forums: ForumResume[];
  prives?: boolean;
}) {
  return (
    <ul className="mt-3 grid gap-3 sm:grid-cols-2">
      {forums.map((f) => (
        <li key={f.id}>
          <Link
            to={prives ? "/mon-club/forums/$id" : "/forums/$id"}
            params={{ id: f.id }}
            className="flex h-full items-start gap-3 rounded-2xl bg-mist-soft p-4 ring-1 ring-border transition hover:ring-logo-blue/40"
          >
            <MessagesSquare aria-hidden className="mt-0.5 size-5 shrink-0 text-logo-blue" />
            <span>
              <span className="block font-bold leading-tight text-ink">{f.titre}</span>
              <span className="mt-1 block text-sm text-muted-foreground">
                {nombreMessages(f.messages)}
                {f.etat !== "ouvert" && ` · ${m.club_forum_ferme()}`}
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function ForumsDuClub({ forums }: { forums: ForumResume[] }) {
  return (
    <>
      <h3 className="mt-8 text-lg font-extrabold text-ink">{m.club_forums()}</h3>
      {forums.length === 0 ? (
        <p className="mt-2 font-medium text-muted-foreground">{m.club_forums_aucun()}</p>
      ) : (
        <>
          <ListeForums forums={forums} />
          <ContenuEnFrancais className="mt-2" />
        </>
      )}
    </>
  );
}
