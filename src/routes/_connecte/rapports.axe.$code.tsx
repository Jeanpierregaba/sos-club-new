import { createFileRoute, Link, notFound, redirect, useNavigate } from "@tanstack/react-router";
import { ArrowLeft, Plus } from "lucide-react";
import { useState } from "react";

import { ListeRapports } from "@/components/rapports/ListeRapports";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Button } from "@/components/ui/button";
import {
  chargerRapportsDunAxe,
  creerRapport,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
} from "@/lib/api/client";
import { compteursAxe } from "@/lib/rapports";

export const Route = createFileRoute("/_connecte/rapports/axe/$code")({
  gcTime: 0,
  beforeLoad: ({ context }) => {
    if (context.moi.role === "admin") throw redirect({ to: "/admin" });
  },
  loader: async ({ params }) => {
    try {
      return await chargerRapportsDunAxe(params.code);
    } catch (e) {
      if (e instanceof ErreurApi && e.statut === 404) throw notFound();
      // Ni club ni rapport : la page « Rapports » explique pourquoi.
      if (e instanceof ErreurApi && e.statut === 403) throw redirect({ to: "/rapports" });
      throw e;
    }
  },
  head: () => ({
    meta: [
      { title: "Rapports d'un axe — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  notFoundComponent: () => (
    <main className="min-h-screen bg-carnet px-4 py-10">
      <p className="mx-auto max-w-xl rounded-3xl bg-card p-8 text-center font-semibold shadow-card">
        Cet axe est introuvable.{" "}
        <Link to="/rapports" className="text-logo-blue underline">
          Retour aux rapports
        </Link>
      </p>
    </main>
  ),
  component: RapportsDunAxe,
});

// Les rapports d'activité d'un axe (spec 056) : les miens, brouillons compris, et ceux du club déjà soumis.
function RapportsDunAxe() {
  const { axe, rapports, club, peut_deposer } = Route.useLoaderData();
  const navigate = useNavigate();
  const [erreur, setErreur] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);
  const compteurs = compteursAxe(axe);

  const nouveau = async () => {
    setErreur(null);
    setOccupe(true);
    try {
      const rapport = await creerRapport("activite", axe.code);
      await navigate({ to: "/rapports/$id", params: { id: rapport.id } });
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setOccupe(false);
    }
  };

  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-3xl">
        <Link
          to="/rapports"
          className="inline-flex items-center gap-2 text-sm font-bold text-logo-blue hover:underline"
        >
          <ArrowLeft className="size-4" /> Rapports
        </Link>
        <p className="mt-4 flex items-center gap-3 text-sm font-extrabold uppercase tracking-widest text-logo-red">
          <span className="h-1 w-8 rounded-full bg-primary" />
          Rapports d'activité
        </p>
        <h1 className="mt-3 break-words text-3xl leading-tight text-logo-blue md:text-4xl">
          {axe.libelle}
        </h1>
        <p className="mt-3 text-muted-foreground">{axe.description}</p>
        {compteurs && (
          <p className="mt-2 text-sm font-bold text-ink">
            {club?.nom}, année académique : {compteurs}
          </p>
        )}

        <div className="mt-6">
          {peut_deposer ? (
            <Button
              className="btn-fx h-auto whitespace-normal rounded-full py-2.5 font-bold"
              disabled={occupe}
              onClick={nouveau}
            >
              <Plus className="size-4" /> Nouveau rapport pour cet axe
            </Button>
          ) : (
            <p className="rounded-3xl bg-card p-4 text-sm font-semibold shadow-card">
              {axe.ouvert
                ? "Tu ne peux plus déposer de rapport pour ce club : tu retrouves ici les tiens."
                : "Cet axe est fermé : il ne reçoit plus de nouveau rapport."}
            </p>
          )}
          {erreur && (
            <p role="alert" className="mt-3 font-semibold text-logo-red">
              {erreur}
            </p>
          )}
        </div>

        <h2 className="mt-8 font-display text-2xl text-ink">Rapports de cet axe</h2>
        <div className="mt-4">
          <ListeRapports rapports={rapports} vide="Aucun rapport pour cet axe pour l'instant." />
        </div>
      </div>
    </main>
  );
}
