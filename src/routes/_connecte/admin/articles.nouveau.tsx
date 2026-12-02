import { createFileRoute, Link, redirect } from "@tanstack/react-router";
import { ArrowLeft } from "lucide-react";

import { Editeur } from "@/components/articles/Editeur";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { peutNational } from "@/lib/admin";
import { chargerAxes } from "@/lib/api/client";

export const Route = createFileRoute("/_connecte/admin/articles/nouveau")({
  beforeLoad: ({ context }) => {
    if (!peutNational(context.admin, "contenus", "creer"))
      throw redirect({ to: "/admin/articles" });
  },
  loader: () => chargerAxes(),
  head: () => ({ meta: [{ title: "Nouvel article — Administration" }] }),
  errorComponent: ServiceIndisponible,
  component: NouvelArticle,
});

function NouvelArticle() {
  const axes = Route.useLoaderData();
  const { admin } = Route.useRouteContext();
  return (
    <div className="space-y-4">
      <Link
        to="/admin/articles"
        className="inline-flex items-center gap-1.5 text-sm font-bold text-logo-blue"
      >
        <ArrowLeft className="size-4" /> Tous les articles
      </Link>
      <Editeur
        article={null}
        axes={axes}
        eleve={false}
        nature="equipe"
        droits={{
          publier: peutNational(admin, "contenus", "approuver"),
          soumettre: peutNational(admin, "contenus", "soumettre"),
        }}
      />
    </div>
  );
}
