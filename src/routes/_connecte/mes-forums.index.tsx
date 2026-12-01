import { createFileRoute, Link, redirect } from "@tanstack/react-router";
import { ArrowLeft, Flag, MessageSquarePlus } from "lucide-react";

import { EtatContenu } from "@/components/articles/EtatContenu";
import { CarteForum } from "@/components/forums/CarteForum";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { chargerAxes, chargerMesForums, ErreurApi } from "@/lib/api/client";

// Les forums du club, pour ses encadreurs (spec 058).
export const Route = createFileRoute("/_connecte/mes-forums/")({
  gcTime: 0,
  beforeLoad: ({ context }) => {
    if (context.moi.role !== "encadreur") throw redirect({ to: "/mon-espace" });
  },
  loader: async () => {
    const axes = await chargerAxes().catch(() => []);
    try {
      return { axes, mes: await chargerMesForums(), refus: null };
    } catch (e) {
      if (e instanceof ErreurApi && (e.statut === 403 || e.statut === 404))
        return { axes, mes: null, refus: e.message };
      throw e;
    }
  },
  head: () => ({
    meta: [
      { title: "Mes forums — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  component: MesForums,
});

function MesForums() {
  const { axes, mes, refus } = Route.useLoaderData();
  const axe = (code: string) => axes.find((a) => a.code === code)?.libelle ?? code;
  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-4xl">
        <Link
          to="/mon-espace"
          className="inline-flex items-center gap-2 text-sm font-bold text-logo-blue hover:underline"
        >
          <ArrowLeft className="size-4" /> Mon espace
        </Link>
        <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
          <h1 className="text-4xl leading-tight md:text-5xl">
            <span className="text-logo-blue">Mes</span> <span className="text-primary">forums</span>
          </h1>
          {mes?.peut_creer && (
            <Link
              to="/mes-forums/nouveau"
              className="btn-fx inline-flex h-12 items-center gap-2 rounded-full bg-primary px-6 font-bold text-primary-foreground"
            >
              <MessageSquarePlus className="size-5" /> Créer un forum
            </Link>
          )}
        </div>
        <p className="mt-3 max-w-2xl font-medium text-muted-foreground">
          Tous les encadreurs du club animent ses forums avec les mêmes droits. Un forum public
          validé te rapporte des points, deux fois par mois au plus ; un forum privé n'en rapporte
          pas.
        </p>
        {(refus ?? mes?.raison) && (
          <p className="mt-6 rounded-2xl bg-sun/25 px-4 py-3 text-sm font-semibold">
            {refus ?? mes?.raison}
          </p>
        )}
        {mes && mes.forums.length === 0 && (
          <p className="mt-6 rounded-[1.75rem] border border-dashed p-8 text-center font-semibold text-muted-foreground">
            {mes.club} n'a pas encore de forum.
          </p>
        )}
        {mes && mes.forums.length > 0 && (
          <ul className="mt-6 grid gap-4">
            {mes.forums.map((f) => (
              <li key={f.id}>
                <Link
                  to="/mes-forums/$id"
                  params={{ id: f.id }}
                  className="group block rounded-[1.5rem]"
                >
                  <CarteForum forum={f} axe={axe(f.axe_code)}>
                    {f.etat_contenu && <EtatContenu etat={f.etat_contenu} enLigne={f.en_ligne} />}
                    {f.signalements > 0 && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-logo-red px-2.5 py-0.5 text-white">
                        <Flag aria-hidden className="size-3" /> {f.signalements} à traiter
                      </span>
                    )}
                  </CarteForum>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </main>
  );
}
