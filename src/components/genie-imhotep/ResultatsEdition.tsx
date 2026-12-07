import { Award, Crown, Medal, Trophy } from "lucide-react";

import { ContenuEnFrancais } from "@/components/ContenuEnFrancais";
import { EnTete } from "@/components/EnTete";
import { retard } from "@/components/SiteMotion";
import type { ClubGeniePublic, EditionGeniePublic, EtapeGenie } from "@/lib/api/client";
import type { Edition } from "@/lib/genie-imhotep-editions";
import { ETAPES_GENIE } from "@/lib/genie-imhotep";
import { formatDeLaLangue } from "@/lib/langues";
import { m } from "@/paraglide/messages.js";

// Les résultats publics d'une édition de l'API (spec 068) : le podium et les joueurs primés dans le Palmarès, les
// rencontres phase par phase dans le Hall of Fame, et les clubs en lice dans les deux. Avant le coup d'envoi, seuls
// les clubs paraissent. Aucun nom d'élève : un primé paraît par son pseudonyme, ou « Un élève de … » (API).

const ETAPES: Record<EtapeGenie, () => string> = {
  prefectorale: () => m.gres_etape_prefectorale(),
  communale: () => m.gres_etape_communale(),
  inspectorale: () => m.gres_etape_inspectorale(),
  regionale: () => m.gres_etape_regionale(),
  quart: () => m.gres_etape_quart(),
  demi: () => m.gres_etape_demi(),
  finale: () => m.gres_etape_finale(),
};

const dateDuMatch = (iso: string) =>
  new Date(iso).toLocaleDateString(formatDeLaLangue(), {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });

type Rencontre = EditionGeniePublic["rencontres"][number];
const vainqueur = (r: Rencontre) => (r.gagnant === "a" ? r.club_a : r.club_b);
const vaincu = (r: Rencontre) => (r.gagnant === "a" ? r.club_b : r.club_a);

function Club({ club, clair = false }: { club: ClubGeniePublic; clair?: boolean }) {
  return (
    <span className="block min-w-0">
      <span className="block font-display text-xl leading-tight md:text-2xl">{club.nom}</span>
      <span
        className={`mt-1 block text-xs font-bold ${clair ? "text-ink/70" : "text-muted-foreground"}`}
      >
        {club.etablissement} · {m.gres_dre({ dre: club.dre })}
      </span>
    </span>
  );
}

function Podium({ rencontres }: { rencontres: Rencontre[] }) {
  const finale = rencontres.find((r) => r.etape === "finale");
  if (!finale)
    return (
      <p className="rounded-3xl bg-white p-6 font-semibold text-muted-foreground ring-1 ring-border">
        {m.gres_podium_attente()}
      </p>
    );
  const marches = [
    { titre: m.edition_champion(), clubs: [vainqueur(finale)], icone: Crown, fond: "bg-sun" },
    {
      titre: m.gpal_finaliste(),
      clubs: [vaincu(finale)],
      icone: Medal,
      fond: "bg-[color-mix(in_oklch,var(--sky)_35%,white)]",
    },
    {
      titre: m.gpal_demi_finalistes(),
      clubs: rencontres.filter((r) => r.etape === "demi").map(vaincu),
      icone: Award,
      fond: "bg-[color-mix(in_oklch,var(--tangerine)_35%,white)]",
    },
  ].filter((marche) => marche.clubs.length > 0);
  return (
    <ol className="grid gap-5 md:grid-cols-3">
      {marches.map((marche, i) => (
        <li
          key={marche.titre}
          data-reveal
          style={retard(i)}
          className={`rounded-3xl p-6 shadow-card ring-1 ring-border ${marche.fond}`}
        >
          <marche.icone aria-hidden className="size-8 text-ink" />
          <p className="mt-3 text-xs font-extrabold uppercase tracking-widest text-logo-red">
            {marche.titre}
          </p>
          <ul className="mt-3 grid gap-3 text-ink">
            {marche.clubs.map((club) => (
              <li key={`${club.nom}-${club.etablissement}`}>
                <Club club={club} clair />
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ol>
  );
}

function Primes({ primes }: { primes: EditionGeniePublic["primes"] }) {
  if (primes.length === 0)
    return (
      <p className="rounded-3xl bg-mist-soft p-6 font-semibold text-muted-foreground">
        {m.gres_primes_attente()}
      </p>
    );
  return (
    <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
      {primes.map((p, i) => (
        <li
          key={`${p.joueur}-${p.distinction}-${i}`}
          data-reveal
          style={retard(i % 3)}
          className="rounded-3xl bg-white p-6 shadow-card ring-1 ring-border"
        >
          <span className="inline-flex size-12 items-center justify-center rounded-2xl bg-sun text-ink">
            <Trophy aria-hidden className="size-6" />
          </span>
          <p className="mt-4 text-xs font-extrabold uppercase tracking-widest text-logo-red">
            {p.distinction}
          </p>
          <p className="mt-1 font-display text-2xl text-logo-blue">
            {p.joueur ?? m.gres_eleve_de({ etablissement: p.etablissement })}
          </p>
          <p className="mt-1 text-sm font-bold text-muted-foreground">
            {p.etablissement}
            {p.club && ` · ${p.club}`}
          </p>
        </li>
      ))}
    </ul>
  );
}

function CarteRencontre({ r }: { r: Rencontre }) {
  const camp = (club: ClubGeniePublic, points: number, gagne: boolean) => (
    <div className={`flex items-center justify-between gap-3 ${gagne ? "" : "opacity-70"}`}>
      <span className="min-w-0">
        <span className="flex items-center gap-1.5 font-bold leading-tight text-logo-blue">
          {gagne && <Crown aria-label={m.gres_vainqueur()} className="size-4 text-tangerine" />}
          {club.nom}
        </span>
        <span className="block text-xs font-semibold text-muted-foreground">
          {club.etablissement} · {m.gres_dre({ dre: club.dre })}
        </span>
      </span>
      <span className={`font-display text-3xl tabular-nums ${gagne ? "text-ink" : "text-ink/50"}`}>
        {points}
      </span>
    </div>
  );
  return (
    <li className="rounded-3xl bg-white p-5 shadow-card ring-1 ring-border">
      {(r.groupe || r.joue_le) && (
        <p className="mb-3 text-xs font-extrabold uppercase tracking-widest text-muted-foreground">
          {[r.groupe, r.joue_le && dateDuMatch(r.joue_le)].filter(Boolean).join(" · ")}
        </p>
      )}
      <p className="sr-only">{m.gres_score({ a: String(r.points_a), b: String(r.points_b) })}</p>
      <div className="grid gap-3">
        {camp(r.club_a, r.points_a, r.gagnant === "a")}
        {camp(r.club_b, r.points_b, r.gagnant === "b")}
      </div>
    </li>
  );
}

// Les phases jouées, la plus avancée d'abord : la finale en tête.
function Rencontres({ edition }: { edition: EditionGeniePublic }) {
  const etapes = [...ETAPES_GENIE]
    .reverse()
    .filter(
      (e) =>
        edition.rencontres.some((r) => r.etape === e) ||
        edition.qualifications.some((q) => q.etape === e),
    );
  if (etapes.length === 0)
    return (
      <p className="rounded-3xl bg-white p-6 font-semibold text-muted-foreground ring-1 ring-border">
        {m.gres_rencontres_aucune()}
      </p>
    );
  return (
    <div className="grid gap-12">
      {etapes.map((etape) => {
        const qualifies = edition.qualifications.filter((q) => q.etape === etape);
        return (
          <section key={etape} aria-labelledby={`etape-${etape}`}>
            <h3 id={`etape-${etape}`} className="text-2xl text-logo-blue md:text-3xl">
              {ETAPES[etape]()}
            </h3>
            <ul className="mt-5 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {edition.rencontres
                .filter((r) => r.etape === etape)
                .map((r, i) => (
                  <CarteRencontre key={`${r.club_a.nom}-${r.club_b.nom}-${i}`} r={r} />
                ))}
            </ul>
            {qualifies.length > 0 && (
              <div className="mt-4 rounded-3xl bg-mist-soft p-5">
                <p className="text-xs font-extrabold uppercase tracking-widest text-logo-red">
                  {m.gres_qualifies()}
                </p>
                <ul className="mt-2 grid gap-1 font-semibold">
                  {qualifies.map((q) => (
                    <li key={`${q.club.nom}-${q.club.etablissement}`}>
                      {q.club.nom}{" "}
                      <span className="text-sm text-muted-foreground">
                        · {q.club.etablissement} · {m.gres_dre({ dre: q.club.dre })}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}

// Les clubs validés, groupés par DRE (l'API les trie déjà par DRE puis par nom).
function Clubs({ clubs }: { clubs: ClubGeniePublic[] }) {
  if (clubs.length === 0)
    return (
      <p className="rounded-3xl bg-white p-6 font-semibold text-muted-foreground ring-1 ring-border">
        {m.gres_clubs_aucun()}
      </p>
    );
  const parDre = new Map<string, ClubGeniePublic[]>();
  for (const c of clubs) parDre.set(c.dre, [...(parDre.get(c.dre) ?? []), c]);
  return (
    <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
      {[...parDre].map(([dre, liste], i) => (
        <section
          key={dre}
          data-reveal
          style={retard(i % 3)}
          aria-label={m.gres_dre({ dre })}
          className="rounded-3xl bg-white p-6 shadow-card ring-1 ring-border"
        >
          <p className="text-xs font-extrabold uppercase tracking-widest text-logo-red">
            {m.gres_dre({ dre })}
          </p>
          <ul className="mt-3 grid gap-2">
            {liste.map((c) => (
              <li key={`${c.nom}-${c.etablissement}`}>
                <span className="block font-bold leading-tight text-logo-blue">{c.nom}</span>
                <span className="block text-sm font-semibold text-muted-foreground">
                  {c.etablissement}
                </span>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

export function ResultatsEdition({
  edition,
  statut,
  vue,
}: {
  edition: EditionGeniePublic;
  statut: Edition["statut"];
  vue: "palmares" | "hall-of-fame";
}) {
  const jouee = statut !== "a-venir";
  return (
    <>
      {jouee && vue === "palmares" && (
        <>
          <section className="mx-auto max-w-7xl px-5 py-20">
            <EnTete
              sur={m.gpal_phase_nationale()}
              bleu={m.gpal_podium_bleu()}
              vert={m.gpal_podium_vert()}
            >
              {m.gres_podium_texte()}
            </EnTete>
            <ContenuEnFrancais className="mt-4" />
            <div className="mt-10">
              <Podium rencontres={edition.rencontres} />
            </div>
          </section>
          <section className="bg-white py-20">
            <div className="mx-auto max-w-7xl px-5">
              <EnTete
                sur={m.gpal_talents_sur()}
                bleu={m.gpal_talents_bleu()}
                vert={m.gpal_talents_vert()}
              >
                {m.gpal_talents_texte()}
              </EnTete>
              <div className="mt-10">
                <Primes primes={edition.primes} />
              </div>
            </div>
          </section>
        </>
      )}
      {jouee && vue === "hall-of-fame" && (
        <section className="mx-auto max-w-7xl px-5 py-20">
          <EnTete
            sur={m.gres_rencontres_sur()}
            bleu={m.gres_rencontres_bleu()}
            vert={m.gres_rencontres_vert()}
          >
            {m.gres_rencontres_texte()}
          </EnTete>
          <ContenuEnFrancais className="mt-4" />
          <div className="mt-10">
            <Rencontres edition={edition} />
          </div>
        </section>
      )}
      <section className="mx-auto max-w-7xl px-5 py-20">
        <EnTete sur={m.gres_clubs_sur()} bleu={m.gres_clubs_bleu()} vert={m.gres_clubs_vert()}>
          {m.gres_clubs_texte()}
        </EnTete>
        <ContenuEnFrancais className="mt-4" />
        <div className="mt-10">
          <Clubs clubs={edition.clubs} />
        </div>
      </section>
    </>
  );
}
