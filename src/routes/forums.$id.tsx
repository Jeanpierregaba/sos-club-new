import { createFileRoute, Link, notFound, useRouter } from "@tanstack/react-router";
import { ArrowLeft, Settings2 } from "lucide-react";

import { ContenuEnFrancais } from "@/components/ContenuEnFrancais";
import { FilAriane } from "@/components/FilAriane";
import { EnTeteForum } from "@/components/forums/EnTeteForum";
import { FilForum } from "@/components/forums/FilForum";
import { RappelForum } from "@/components/forums/RappelForum";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { chargerAxes, chargerForum, ErreurApi } from "@/lib/api/client";
import { m } from "@/paraglide/messages.js";

export const Route = createFileRoute("/forums/$id")({
  loader: async ({ params }) => {
    try {
      const [forum, axes] = await Promise.all([
        chargerForum("public", params.id),
        chargerAxes().catch(() => []),
      ]);
      return { forum, axe: axes.find((a) => a.code === forum.axe_code)?.libelle ?? forum.axe_code };
    } catch (e) {
      if (e instanceof ErreurApi && (e.statut === 404 || e.statut === 422)) throw notFound();
      throw e;
    }
  },
  head: ({ loaderData }) => ({
    meta: [
      { title: m.forums_page_titre({ titre: loaderData?.forum.titre ?? m.menu_forums() }) },
      { name: "description", content: loaderData?.forum.presentation.slice(0, 160) ?? "" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  notFoundComponent: Introuvable,
  component: ForumPublic,
});

function Introuvable() {
  return (
    <div className="min-h-screen bg-carnet text-ink">
      <SiteHeader />
      <main className="mx-auto max-w-3xl px-5 py-20 text-center">
        <h1 className="text-4xl text-logo-blue">{m.forums_introuvable()}</h1>
        <p className="mt-4 font-medium text-muted-foreground">{m.forums_introuvable_texte()}</p>
        <Link to="/forums" className="mt-8 inline-flex font-bold text-logo-blue hover:underline">
          {m.forums_tous()}
        </Link>
      </main>
      <SiteFooter />
    </div>
  );
}

function ForumPublic() {
  const { forum, axe } = Route.useLoaderData();
  const router = useRouter();
  return (
    <div className="min-h-screen overflow-x-clip bg-carnet text-ink">
      <SiteHeader />
      <main className="mx-auto max-w-4xl space-y-5 px-5 pb-20 pt-8">
        <FilAriane
          rubrique={m.menu_vie_du_club()}
          parent={{ t: m.menu_forums(), href: "/forums" }}
          page={forum.titre}
        />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to="/forums"
            className="inline-flex items-center gap-1.5 text-sm font-bold text-logo-blue hover:underline"
          >
            <ArrowLeft className="size-4" /> {m.forums_tous()}
          </Link>
          {forum.droits.animer && (
            <Link
              to="/mes-forums/$id"
              params={{ id: forum.id }}
              className="inline-flex h-11 items-center gap-2 rounded-full bg-white px-4 text-sm font-bold text-logo-blue shadow-sm hover:bg-mist"
            >
              <Settings2 className="size-4" /> Animer ce forum
            </Link>
          )}
        </div>
        <ContenuEnFrancais />
        <EnTeteForum forum={forum} axe={axe} />
        <RappelForum />
        <FilForum key={forum.id} forum={forum} onChange={() => router.invalidate()} />
      </main>
      <SiteFooter />
    </div>
  );
}
