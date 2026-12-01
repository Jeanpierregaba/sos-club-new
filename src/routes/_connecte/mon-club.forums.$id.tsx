import { createFileRoute, Link, notFound, useRouter } from "@tanstack/react-router";
import { ArrowLeft, Settings2 } from "lucide-react";

import { EnTeteForum } from "@/components/forums/EnTeteForum";
import { FilForum } from "@/components/forums/FilForum";
import { RappelForum } from "@/components/forums/RappelForum";
import { PageArticle } from "@/components/articles/PageArticle";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { chargerAxes, chargerForum, ErreurApi } from "@/lib/api/client";

export const Route = createFileRoute("/_connecte/mon-club/forums/$id")({
  gcTime: 0,
  loader: async ({ params }) => {
    try {
      const [forum, axes] = await Promise.all([
        chargerForum("prive", params.id),
        chargerAxes().catch(() => []),
      ]);
      return { forum, axe: axes.find((a) => a.code === forum.axe_code)?.libelle ?? forum.axe_code };
    } catch (e) {
      if (e instanceof ErreurApi && (e.statut === 404 || e.statut === 422)) throw notFound();
      throw e;
    }
  },
  head: () => ({
    meta: [
      { title: "Forum de mon club — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  notFoundComponent: () => (
    <PageArticle titre="Forum" accent="introuvable" retour="club">
      <p className="font-medium text-muted-foreground">
        Ce forum n'existe pas, ou n'est plus ouvert à ton club.
      </p>
    </PageArticle>
  ),
  component: ForumPrive,
});

function ForumPrive() {
  const { forum, axe } = Route.useLoaderData();
  const router = useRouter();
  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-3xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to="/mon-club/forums"
            className="inline-flex items-center gap-2 text-sm font-bold text-logo-blue hover:underline"
          >
            <ArrowLeft className="size-4" /> Forums de mon club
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
        <EnTeteForum forum={forum} axe={axe} />
        <RappelForum prive />
        <FilForum key={forum.id} forum={forum} onChange={() => router.invalidate()} />
      </div>
    </main>
  );
}
