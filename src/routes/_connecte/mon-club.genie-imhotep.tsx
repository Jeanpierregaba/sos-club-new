import { createFileRoute, Link, redirect } from "@tanstack/react-router";
import { ArrowLeft } from "lucide-react";

import { FicheInscription } from "@/components/genie-imhotep/FicheInscription";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { chargerGenieClub, ErreurApi } from "@/lib/api/client";

// Inscription du club au Championnat national Génie Imhotep (spec 068), par un encadrant rattaché.
export const Route = createFileRoute("/_connecte/mon-club/genie-imhotep")({
  gcTime: 0,
  beforeLoad: ({ context }) => {
    if (context.moi.role !== "encadreur") throw redirect({ to: "/mon-espace" });
  },
  loader: async () => {
    try {
      return { vue: await chargerGenieClub(), message: null };
    } catch (e) {
      // Compte pas encore vérifié, pas de club, ou club pas encore actif : la page le dit simplement.
      if (e instanceof ErreurApi && (e.statut === 403 || e.statut === 404))
        return { vue: null, message: e.message };
      throw e;
    }
  },
  head: () => ({
    meta: [
      { title: "Championnat Génie Imhotep — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  component: PageGenieClub,
});

function PageGenieClub() {
  const { vue, message } = Route.useLoaderData();

  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-4xl">
        <Link
          to="/mon-club-sante"
          className="inline-flex items-center gap-2 text-sm font-bold text-logo-blue hover:underline"
        >
          <ArrowLeft className="size-4" /> Mon Club Santé
        </Link>
        <p className="mt-6 flex items-center gap-3 text-sm font-extrabold uppercase tracking-widest text-logo-red">
          <span className="h-1 w-8 rounded-full bg-primary" />
          Fiche d'inscription
        </p>
        <h1 className="mt-3 text-4xl leading-tight md:text-5xl">
          <span className="text-logo-blue">Championnat</span>{" "}
          <span className="text-primary">Génie Imhotep</span>
        </h1>
        {vue ? (
          <>
            <p className="mt-4 font-medium text-ink/80">
              Inscris {vue.club.nom} au championnat national. Tous les encadrants du club voient et
              modifient la même fiche ; l'équipe la valide ensuite.
            </p>
            {vue.edition ? (
              <FicheInscription initiale={vue} />
            ) : (
              <p className="mt-6 rounded-3xl bg-white p-6 font-medium text-ink/80 shadow-card ring-1 ring-border">
                Aucune édition du championnat n'est prévue pour l'instant.
              </p>
            )}
          </>
        ) : (
          <p className="mt-6 rounded-3xl bg-white p-6 font-medium text-ink/80 shadow-card ring-1 ring-border">
            {message}
          </p>
        )}
      </div>
    </main>
  );
}
