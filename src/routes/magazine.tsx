import { useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowDown, ArrowRight, Loader2, Newspaper, PenLine } from "lucide-react";
import { EnTete } from "@/components/EnTete";
import { FilAriane } from "@/components/FilAriane";
import { SiteHeader } from "@/components/SiteHeader";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteMotion, retard } from "@/components/SiteMotion";
import couverture from "@/assets/story2.jpg";
import { Couverture } from "@/components/articles/Galerie";
import { ContenuEnFrancais } from "@/components/ContenuEnFrancais";
import {
  chargerArticles,
  chargerAxes,
  MESSAGE_INDISPONIBLE,
  type ArticlesPublics,
  type ResumeArticle,
} from "@/lib/api/client";
import { signer } from "@/lib/articles";
import { filtresPage } from "@/lib/magazine";
import { formatDeLaLangue } from "@/lib/langues";
import { m } from "@/paraglide/messages.js";

export const Route = createFileRoute("/magazine")({
  head: () => ({
    meta: [
      { title: m.mag_meta_titre() },
      { name: "description", content: m.mag_meta_description() },
      { property: "og:title", content: m.mag_meta_og() },
    ],
  }),
  // Le filtre d'axe est dans l'adresse (spec 061) ; un axe inconnu montre tout.
  validateSearch: (search: Record<string, unknown>): Recherche =>
    typeof search["axe"] === "string" && search["axe"] ? { axe: search["axe"] } : {},
  loaderDeps: ({ search }) => search,
  // Sans l'API, le magazine s'affiche quand même, avec son état vide.
  loader: async ({ deps }) => {
    const axes = await chargerAxes().catch(() => []);
    const axe = axes.some((a) => a.code === deps.axe) ? deps.axe : undefined;
    const articles = await chargerArticles(filtresPage(axe, 1)).catch(() => null);
    return { articles, axes, axe };
  },
  component: Magazine,
});

type Recherche = { axe?: string };

// `publie_le` est une date sans heure : midi UTC évite tout décalage de jour.
const date = (iso: string) =>
  new Date(`${iso}T12:00:00Z`).toLocaleDateString(formatDeLaLangue(), {
    timeZone: "UTC",
    day: "numeric",
    month: "long",
    year: "numeric",
  });

function Magazine() {
  const { articles: premiere, axes, axe } = Route.useLoaderData();
  // « Voir plus » ajoute les pages suivantes ; un nouveau filtre repart de la première.
  const [suite, setSuite] = useState<{ cle: string; pages: ArticlesPublics[] }>({
    cle: "",
    pages: [],
  });
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState(false);
  const cle = axe ?? "";
  const pagesChargees = suite.cle === cle ? suite.pages : [];
  const une = premiere?.une ?? null;
  const autres = [...(premiere?.articles ?? []), ...pagesChargees.flatMap((p) => p.articles)];
  const derniere = pagesChargees.at(-1) ?? premiere;
  const encore = !!derniere && derniere.page < derniere.pages;

  const voirPlus = async () => {
    if (!derniere) return;
    setChargement(true);
    setErreur(false);
    try {
      // `une: true` comme pour la page 1 : l'API retire la une de toutes les pages, sans quoi un article se répète.
      const page = await chargerArticles(filtresPage(axe, derniere.page + 1));
      setSuite({ cle, pages: [...pagesChargees, page] });
    } catch {
      setErreur(true);
    } finally {
      setChargement(false);
    }
  };

  return (
    <div className="min-h-screen overflow-x-clip bg-carnet text-ink">
      <SiteMotion />
      <SiteHeader />

      {/* Bannière façon couverture : le titre de presse à gauche, la « une » du numéro à droite. */}
      <section className="relative isolate overflow-hidden bg-linear-to-br from-logo-red to-rose text-white">
        <div
          aria-hidden
          className="absolute inset-0 -z-10 bg-[repeating-linear-gradient(135deg,oklch(1_0_0/0.05)_0_2px,transparent_2px_14px)]"
        />
        <div className="mx-auto grid max-w-7xl items-center gap-12 px-5 pb-20 pt-8 md:pt-12 lg:grid-cols-[1.15fr_1fr]">
          <div>
            <FilAriane rubrique={m.menu_actualites()} page={m.menu_magazine()} clair />
            <div data-reveal="left" className="pt-12">
              <span className="inline-flex items-center gap-2 rounded-full bg-white px-4 py-1.5 text-xs font-extrabold uppercase tracking-wide text-logo-red">
                <Newspaper className="size-4" /> {m.mag_blog()}
              </span>
              <h1 className="mt-5 text-5xl leading-[0.95] md:text-6xl">
                <span className="block">{m.mag_titre_1()}</span>
                <span className="block text-sun">{m.mag_titre_2()}</span>
              </h1>
              <p className="mt-6 max-w-xl text-lg font-medium text-white/90">{m.mag_intro()}</p>
              <ul className="mt-6 flex flex-wrap gap-2">
                {[
                  m.mag_tag_terrain(),
                  m.mag_rubrique_paroles(),
                  m.mag_tag_prevention(),
                  m.mag_tag_emissions(),
                ].map((t) => (
                  <li
                    key={t}
                    className="rounded-full bg-white/15 px-3 py-1 text-sm font-bold ring-1 ring-white/30"
                  >
                    {t}
                  </li>
                ))}
              </ul>
              <a
                href="#articles"
                className="btn-fx mt-8 inline-flex items-center gap-2 rounded-full bg-primary px-7 py-3 text-[15px] font-bold text-primary-foreground shadow-card"
              >
                {m.mag_lire_articles()} <ArrowDown className="size-4" />
              </a>
              {/* Écrire : un élève ou un encadreur connecté (spec 023) ; sinon, la connexion d'abord. */}
              <Link
                to="/mes-articles"
                className="btn-fx ml-3 mt-8 inline-flex items-center gap-2 rounded-full bg-white px-7 py-3 text-[15px] font-bold text-logo-red shadow-card"
              >
                <PenLine className="size-4" /> {m.articles_ecrire()}
              </Link>
            </div>
          </div>

          <div data-reveal="right" className="relative mx-auto w-full max-w-sm">
            <div className="rotate-3 overflow-hidden rounded-[1.5rem] bg-white text-ink shadow-[0_30px_60px_-20px_rgb(0_0_0/0.5)]">
              <div className="flex items-baseline justify-between bg-ink px-5 py-3 text-white">
                <span className="font-display text-2xl">{m.mag_mag_sante()}</span>
                <span className="text-xs font-bold text-white/70">{m.mag_numero()}</span>
              </div>
              <div className="relative">
                <img
                  src={couverture}
                  alt={m.mag_couverture_alt()}
                  width={992}
                  height={672}
                  className="aspect-[4/5] w-full object-cover"
                />
                <div className="absolute inset-0 flex flex-col justify-between bg-linear-to-t from-night/90 via-transparent to-night/30 p-5 text-white">
                  <span className="self-start rounded bg-sun px-2 py-1 text-xs font-extrabold uppercase text-ink">
                    {m.mag_une_clubs()}
                  </span>
                  <div>
                    <p className="font-display text-3xl leading-tight">
                      {m.mag_rubrique_paroles()}
                    </p>
                    <p className="mt-1 text-sm font-bold text-white/80">
                      {m.mag_presse_jeunesse()}
                    </p>
                  </div>
                </div>
              </div>
            </div>
            <span className="absolute -left-6 -top-6 inline-flex size-24 -rotate-12 items-center justify-center rounded-full bg-sun text-center font-display text-sm leading-tight text-ink shadow-card">
              {m.mag_nouveau()}
              <br />
              {m.mag_numero_court()}
            </span>
          </div>
        </div>
      </section>

      {/* Articles : un filtre par rubrique, l'article à la une en grand, puis les suivants. */}
      <section id="articles" className="mx-auto max-w-7xl scroll-mt-20 px-5 py-20">
        <EnTete sur={m.mag_une_clubs()} bleu={m.mag_derniers()} vert={m.mag_articles()} />
        {axes.length > 0 && (
          <nav
            aria-label={m.articles_filtrer_axe()}
            data-reveal
            className="mt-8 flex flex-wrap gap-2"
          >
            <Filtre actif={!axe} libelle={m.mag_tous()} />
            {axes.map((a) => (
              <Filtre key={a.code} actif={axe === a.code} libelle={a.libelle} axe={a.code} />
            ))}
          </nav>
        )}
        <ContenuEnFrancais className="mt-4" />

        {!une ? (
          <div className="mt-10 rounded-[1.75rem] border border-dashed p-10 text-center">
            <Newspaper className="mx-auto size-10 text-logo-blue/40" />
            {premiere === null ? (
              <p className="mt-3 font-semibold">{MESSAGE_INDISPONIBLE}</p>
            ) : (
              <>
                <p className="mt-3 font-semibold">
                  {axe ? m.articles_aucun_axe() : m.articles_aucun()}
                </p>
                <p className="text-sm text-muted-foreground">{m.articles_premier()}</p>
              </>
            )}
          </div>
        ) : (
          <>
            <div className="mt-10 grid gap-6 lg:grid-cols-3">
              <CarteArticle article={une} grande />
              {autres.map((a, i) => (
                <CarteArticle key={a.adresse} article={a} rang={i} />
              ))}
            </div>
            {erreur && (
              <p role="alert" className="mt-6 text-center font-semibold text-logo-red">
                {MESSAGE_INDISPONIBLE}
              </p>
            )}
            {encore && (
              <div className="mt-10 text-center">
                <button
                  type="button"
                  onClick={voirPlus}
                  disabled={chargement}
                  className="btn-fx inline-flex items-center gap-2 rounded-full bg-logo-blue px-7 py-3 font-bold text-white shadow-card disabled:opacity-60"
                >
                  {chargement && <Loader2 className="size-4 animate-spin" />} {m.mag_voir_plus()}
                </button>
              </div>
            )}
          </>
        )}
      </section>

      {/* Appel à contributions : le magazine est écrit par les clubs. */}
      <section className="mx-auto max-w-7xl px-5 pb-20">
        <div
          data-reveal="zoom"
          className="grid items-center gap-8 rounded-[2rem] bg-ink p-8 text-white md:p-12 lg:grid-cols-[auto_1fr]"
        >
          <span className="inline-flex size-20 items-center justify-center rounded-3xl bg-sun text-ink">
            <PenLine className="size-10" />
          </span>
          <div>
            <h2 className="text-3xl md:text-4xl">
              {m.mag_histoire_1()} <span className="text-sun">{m.mag_histoire_2()}</span>
            </h2>
            <p className="mt-2 max-w-3xl text-lg font-medium text-white/80">
              {m.mag_histoire_texte()}
            </p>
          </div>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}

function Filtre({ actif, libelle, axe }: { actif: boolean; libelle: string; axe?: string }) {
  return (
    <Link
      to="/magazine"
      // Un second clic sur l'axe choisi montre tout (spec 061).
      search={axe && !actif ? { axe } : {}}
      hash="articles"
      // Le routeur ne marque comme courant qu'un lien de recherche identique ; le filtre choisi le dit lui-même.
      activeOptions={{ exact: true, includeSearch: true }}
      aria-current={actif ? "page" : undefined}
      className={`rounded-full px-4 py-2 text-sm font-bold transition active:scale-95 ${
        actif
          ? "bg-logo-red text-white shadow-card"
          : "bg-white ring-1 ring-border hover:ring-logo-red/40"
      }`}
    >
      {libelle}
    </Link>
  );
}

// Une carte d'article : la couverture, ou un visuel aux couleurs du magazine ; l'axe, la date et la signature.
function CarteArticle({
  article: a,
  grande = false,
  rang = 0,
}: {
  article: ResumeArticle;
  grande?: boolean;
  rang?: number;
}) {
  return (
    <article
      data-reveal
      style={grande ? undefined : retard((rang % 3) + 1)}
      className={`card-fx group relative flex flex-col overflow-hidden rounded-[2rem] bg-white shadow-card ${grande ? "lg:col-span-2 lg:row-span-2" : ""}`}
    >
      {a.couverture ? (
        <Couverture
          adresse={a.adresse}
          photo={a.couverture}
          taille={grande ? "grande" : "vignette"}
          className={grande ? "aspect-[16/10]" : "aspect-[16/9]"}
        />
      ) : (
        <div
          aria-hidden
          className={`flex items-center justify-center bg-linear-to-br from-logo-red to-rose text-white/80 ${grande ? "aspect-[16/10]" : "aspect-[16/9]"}`}
        >
          <Newspaper className={grande ? "size-20" : "size-12"} />
        </div>
      )}
      <div className={`flex flex-1 flex-col ${grande ? "p-7 md:p-9" : "p-6"}`}>
        <p className="flex flex-wrap items-center gap-2 text-sm font-semibold text-muted-foreground">
          <span className="rounded-full bg-logo-red px-2.5 py-0.5 text-[11px] font-extrabold uppercase text-white">
            {a.axe.libelle}
          </span>
          {a.nature === "actualite" && (
            <span className="rounded-full bg-sun/40 px-2.5 py-0.5 text-[11px] font-extrabold uppercase text-ink">
              {m.articles_actualite_club()}
            </span>
          )}
          {date(a.publie_le)}
        </p>
        <h3
          className={
            grande
              ? "mt-3 text-3xl leading-tight text-logo-blue md:text-4xl"
              : "mt-3 font-sans text-xl font-extrabold leading-snug"
          }
        >
          <Link
            to="/articles/$adresse"
            params={{ adresse: a.adresse }}
            className="after:absolute after:inset-0 focus-visible:outline-none"
          >
            {a.titre}
          </Link>
        </h3>
        <p
          className={`mt-3 flex-1 font-medium text-muted-foreground ${grande ? "text-lg" : "line-clamp-3 text-[15px]"}`}
        >
          {a.chapo}
        </p>
        <p className="mt-5 flex items-center justify-between gap-3 border-t pt-4 text-sm font-bold text-muted-foreground">
          <span>{signer(a.signature)}</span>
          <ArrowRight className="size-4 shrink-0 text-primary transition group-hover:translate-x-1" />
        </p>
      </div>
    </article>
  );
}
