import { createFileRoute, Link, redirect } from "@tanstack/react-router";

import { PageArticle } from "@/components/articles/PageArticle";
import { CarteForum } from "@/components/forums/CarteForum";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { chargerAxes, chargerForumsDuClub, ErreurApi } from "@/lib/api/client";

// Les forums privés de mon club (spec 058).
export const Route = createFileRoute("/_connecte/mon-club/forums/")({
  gcTime: 0,
  validateSearch: (search: Record<string, unknown>): { page?: number } => {
    const page = Number(search["page"]);
    return Number.isInteger(page) && page > 1 ? { page } : {};
  },
  beforeLoad: ({ context }) => {
    if (context.moi.role === "admin") throw redirect({ to: "/admin" });
  },
  loaderDeps: ({ search }) => search,
  loader: async ({ deps }) => {
    const axes = await chargerAxes().catch(() => []);
    try {
      return { axes, forums: await chargerForumsDuClub(deps.page ?? 1) };
    } catch (e) {
      // Sans club, ou plus membre : la page le dit simplement.
      if (e instanceof ErreurApi && e.statut === 404) return { axes, forums: null };
      throw e;
    }
  },
  head: () => ({
    meta: [
      { title: "Forums de mon club — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  component: ForumsDuClub,
});

function ForumsDuClub() {
  const { axes, forums } = Route.useLoaderData();
  const { moi } = Route.useRouteContext();
  const axe = (code: string) => axes.find((a) => a.code === code)?.libelle ?? code;
  return (
    <PageArticle titre="Forums" accent="de mon club" retour="club">
      <p className="-mt-2 mb-6 font-medium text-muted-foreground">
        Les discussions réservées aux membres confirmés et aux encadrants de ton club. Les forums
        ouverts à tous sont sur{" "}
        <Link to="/forums" className="font-bold text-logo-blue underline">
          la page Forums
        </Link>
        .
      </p>
      {moi.role === "encadreur" && (
        <Link
          to="/mes-forums"
          className="mb-6 inline-flex h-11 items-center rounded-full bg-logo-blue px-5 text-sm font-bold text-white"
        >
          Créer et animer mes forums
        </Link>
      )}
      {!forums ? (
        <p className="rounded-[1.75rem] border border-dashed p-8 text-center font-semibold text-muted-foreground">
          Rejoins le club de ton établissement pour lire ses forums.
        </p>
      ) : forums.forums.length === 0 ? (
        <p className="rounded-[1.75rem] border border-dashed p-8 text-center font-semibold text-muted-foreground">
          Ton club n'a pas encore de forum privé.
        </p>
      ) : (
        <>
          <ul className="grid gap-4">
            {forums.forums.map((f) => (
              <li key={f.id}>
                <Link
                  to="/mon-club/forums/$id"
                  params={{ id: f.id }}
                  className="group block rounded-[1.5rem]"
                >
                  <CarteForum forum={f} axe={axe(f.axe_code)} />
                </Link>
              </li>
            ))}
          </ul>
          {forums.pages > 1 && (
            <nav aria-label="Pages des forums" className="mt-6 flex items-center gap-4 text-sm">
              {forums.page > 1 && (
                <Link
                  to="/mon-club/forums"
                  search={forums.page > 2 ? { page: forums.page - 1 } : {}}
                  className="font-bold text-logo-blue"
                >
                  Précédents
                </Link>
              )}
              <span>
                Page {forums.page} sur {forums.pages}
              </span>
              {forums.page < forums.pages && (
                <Link
                  to="/mon-club/forums"
                  search={{ page: forums.page + 1 }}
                  className="font-bold text-logo-blue"
                >
                  Suivants
                </Link>
              )}
            </nav>
          )}
        </>
      )}
    </PageArticle>
  );
}
