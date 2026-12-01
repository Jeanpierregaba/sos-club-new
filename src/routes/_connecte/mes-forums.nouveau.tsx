import { createFileRoute, Link, redirect, useNavigate } from "@tanstack/react-router";
import { ArrowLeft } from "lucide-react";

import { FormulaireForum } from "@/components/forums/FormulaireForum";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { chargerAxes, creerForum } from "@/lib/api/client";

export const Route = createFileRoute("/_connecte/mes-forums/nouveau")({
  gcTime: 0,
  beforeLoad: ({ context }) => {
    if (context.moi.role !== "encadreur") throw redirect({ to: "/mon-espace" });
  },
  loader: async () => ({ axes: await chargerAxes() }),
  head: () => ({
    meta: [
      { title: "Créer un forum — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  component: NouveauForum,
});

function NouveauForum() {
  const { axes } = Route.useLoaderData();
  const naviguer = useNavigate();
  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-3xl">
        <Link
          to="/mes-forums"
          className="inline-flex items-center gap-2 text-sm font-bold text-logo-blue hover:underline"
        >
          <ArrowLeft className="size-4" /> Mes forums
        </Link>
        <h1 className="mb-6 mt-4 text-4xl leading-tight md:text-5xl">
          <span className="text-logo-blue">Créer</span>{" "}
          <span className="text-primary">un forum</span>
        </h1>
        <FormulaireForum
          axes={axes}
          avecVisibilite
          bouton="Créer le forum"
          onEnvoi={async (sujet, visibilite) => {
            const forum = await creerForum({ ...sujet, visibilite });
            await naviguer({ to: "/mes-forums/$id", params: { id: forum.id } });
          }}
        />
      </div>
    </main>
  );
}
