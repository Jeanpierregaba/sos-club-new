import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { MessagesSquare } from "lucide-react";

import { ContenuEnFrancais } from "@/components/ContenuEnFrancais";
import { FilAriane } from "@/components/FilAriane";
import { CarteForum } from "@/components/forums/CarteForum";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { SiteMotion } from "@/components/SiteMotion";
import { useMoi } from "@/hooks/use-moi";
import { chargerAxes, chargerForums } from "@/lib/api/client";
import { m } from "@/paraglide/messages.js";

type Recherche = { page?: number; axe?: string };

// Les forums publics (spec 058) : lus par tous, sans compte.
export const Route = createFileRoute("/forums/")({
  validateSearch: (search: Record<string, unknown>): Recherche => {
    const page = Number(search["page"]);
    const axe = typeof search["axe"] === "string" ? search["axe"] : "";
    return {
      ...(Number.isInteger(page) && page > 1 ? { page } : {}),
      ...(axe ? { axe } : {}),
    };
  },
  loaderDeps: ({ search }) => search,
  loader: async ({ deps }) => {
    const [forums, axes] = await Promise.all([
      chargerForums(deps.axe, deps.page ?? 1),
      chargerAxes().catch(() => []),
    ]);
    return { forums, axes };
  },
  head: () => ({
    meta: [
      { title: m.forums_meta_titre() },
      { name: "description", content: m.forums_meta_description() },
      { property: "og:title", content: m.forums_meta_titre() },
    ],
  }),
  errorComponent: ServiceIndisponible,
  component: Forums,
});

function Forums() {
  const { forums, axes } = Route.useLoaderData();
  const recherche = Route.useSearch();
  const naviguer = useNavigate({ from: Route.fullPath });
  const { data: moi } = useMoi();
  const axe = (code: string) => axes.find((a) => a.code === code)?.libelle ?? code;
  const lienEspace =
    moi?.role === "encadreur"
      ? ({ to: "/mes-forums", texte: "Créer et animer mes forums" } as const)
      : moi?.role === "eleve"
        ? ({ to: "/mon-club/forums", texte: "Les forums privés de mon club" } as const)
        : null;

  return (
    <div className="min-h-screen overflow-x-clip bg-carnet text-ink">
      <SiteMotion />
      <SiteHeader />
      <main className="mx-auto max-w-5xl px-5 pb-20 pt-8">
        <FilAriane rubrique={m.menu_vie_du_club()} page={m.menu_forums()} />
        <div className="mt-10">
          <p className="flex items-center gap-3 text-sm font-extrabold uppercase tracking-widest text-logo-red">
            <span className="h-1 w-8 rounded-full bg-primary" />
            {m.forums_surtitre()}
          </p>
          <h1 className="mt-3 text-5xl leading-[0.95] md:text-7xl">
            <span className="text-logo-blue">{m.forums_titre_1()}</span>{" "}
            <span className="text-primary">{m.forums_titre_2()}</span>
          </h1>
          <p className="mt-5 max-w-2xl text-lg font-medium text-muted-foreground">
            {m.forums_intro()}
          </p>
          <ContenuEnFrancais className="mt-3" />
        </div>

        <div className="mt-8 flex flex-wrap items-center gap-3">
          <select
            aria-label={m.agenda_axe()}
            value={recherche.axe ?? ""}
            onChange={(e) =>
              void naviguer({ search: e.target.value ? { axe: e.target.value } : {} })
            }
            className="h-11 max-w-full rounded-full border bg-white px-4 text-sm font-bold outline-none transition focus:border-logo-blue"
          >
            <option value="">{m.forums_tous_les_axes()}</option>
            {axes.map((a) => (
              <option key={a.code} value={a.code}>
                {a.libelle}
              </option>
            ))}
          </select>
          {lienEspace && (
            <Link
              to={lienEspace.to}
              className="inline-flex h-11 items-center gap-2 rounded-full bg-logo-blue px-5 text-sm font-bold text-white"
            >
              <MessagesSquare className="size-4" /> {lienEspace.texte}
            </Link>
          )}
        </div>

        {forums.forums.length === 0 ? (
          <p className="mt-8 rounded-[1.75rem] border border-dashed p-8 text-center font-semibold text-muted-foreground">
            {recherche.axe ? m.forums_aucun_axe() : m.forums_aucun()}
          </p>
        ) : (
          <ul className="mt-8 grid gap-4">
            {forums.forums.map((f) => (
              <li key={f.id}>
                <Link
                  to="/forums/$id"
                  params={{ id: f.id }}
                  className="group block rounded-[1.5rem]"
                >
                  <CarteForum forum={f} axe={axe(f.axe_code)} />
                </Link>
              </li>
            ))}
          </ul>
        )}

        {forums.pages > 1 && (
          <nav aria-label={m.forums_pages_liste()} className="mt-8 flex items-center gap-4 text-sm">
            {forums.page > 1 && (
              <Link
                to="/forums"
                search={{ ...recherche, page: forums.page - 1 }}
                className="font-bold text-logo-blue hover:underline"
              >
                {m.classement_precedents()}
              </Link>
            )}
            <span>
              {m.articles_page_sur({ page: String(forums.page), pages: String(forums.pages) })}
            </span>
            {forums.page < forums.pages && (
              <Link
                to="/forums"
                search={{ ...recherche, page: forums.page + 1 }}
                className="font-bold text-logo-blue hover:underline"
              >
                {m.classement_suivants()}
              </Link>
            )}
          </nav>
        )}
      </main>
      <SiteFooter />
    </div>
  );
}
