import { createFileRoute, Link, redirect } from "@tanstack/react-router";
import { ArrowLeft, Download } from "lucide-react";
import { useState } from "react";

import { ChampsRapport } from "@/components/rapports/ChampsRapport";
import { EtatRapport } from "@/components/rapports/EtatRapport";
import { FormulaireRapport } from "@/components/rapports/FormulaireRapport";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import {
  chargerAxes,
  chargerAgendaDuClub,
  chargerMesRapports,
  chargerRapport,
  chargerSemestresRapport,
  chargerTypesActivite,
  urlDocumentRapport,
  urlPdfRapport,
  urlPhotoRapport,
} from "@/lib/api/client";
import { dateEvenement, depuisLome } from "@/lib/agenda";
import { dateCourte } from "@/lib/dates";
import { MODELES } from "@/lib/rapports";

export const Route = createFileRoute("/_connecte/rapports/$id")({
  gcTime: 0,
  beforeLoad: ({ context }) => {
    if (context.moi.role === "admin") throw redirect({ to: "/admin" });
  },
  loader: async ({ params }) => {
    const rapport = await chargerRapport(params.id);
    if (!rapport.modifiable)
      return { rapport, axes: [], types: [], semestres: [], activites: [], evenements: [] };
    const [axes, types, semestres, mes, agenda] = await Promise.all([
      chargerAxes(),
      chargerTypesActivite(),
      chargerSemestresRapport(),
      // Le mensuel rappelle les rapports d'activité du club, sans les recopier.
      rapport.modele === "mensuel" ? chargerMesRapports().catch(() => null) : null,
      // Spec 041 : les événements passés et publiés du club, à lier au rapport d'activité.
      rapport.modele === "activite" ? chargerAgendaDuClub().catch(() => null) : null,
    ]);
    const activites = mes?.rapports.filter((r) => r.modele === "activite" && r.reference) ?? [];
    const maintenant = Date.now();
    const evenements = (agenda?.evenements ?? [])
      .filter((e) => e.publie && !e.annule_le && typeof e.champs["debut"] === "string")
      .filter((e) => new Date(depuisLome(e.champs["debut"] as string)).getTime() <= maintenant)
      .map((e) => ({
        id: e.id,
        libelle: `${String(e.champs["titre"])} — ${dateEvenement(depuisLome(e.champs["debut"] as string), { day: "numeric", month: "long", year: "numeric" })}`,
      }));
    return { rapport, axes, types, semestres, activites, evenements };
  },
  head: () => ({
    meta: [
      { title: "Rapport — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  component: PageRapport,
});

const DECISIONS: Record<string, string> = {
  approuver: "Approuvé",
  corriger: "Correction demandée",
  refuser: "Refusé",
};

// Un autre rapport repart de son propre état.
function PageRapport() {
  const { id } = Route.useParams();
  return <Rapport key={id} />;
}

function Rapport() {
  const { rapport, axes, types, semestres, activites, evenements } = Route.useLoaderData();
  const [axe, setAxe] = useState(rapport.axe);
  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-3xl space-y-6">
        <nav
          aria-label="Retour"
          className="flex flex-wrap gap-x-4 gap-y-1 text-sm font-bold text-logo-blue"
        >
          <Link to="/rapports" className="inline-flex items-center gap-2 hover:underline">
            <ArrowLeft className="size-4 shrink-0" /> Rapports
          </Link>
          {axe && (
            <Link to="/rapports/axe/$code" params={{ code: axe.code }} className="hover:underline">
              Rapports de cet axe
            </Link>
          )}
        </nav>
        <header>
          <p className="text-xs font-extrabold uppercase tracking-wider text-logo-blue">
            {MODELES[rapport.modele].libelle}
            {rapport.reference && ` · ${rapport.reference}`} · {rapport.club.nom}
          </p>
          <h1 className="mt-2 break-words font-display text-3xl text-ink md:text-4xl">
            {rapport.titre}
          </h1>
          <div className="mt-2 flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
            <EtatRapport etat={rapport.etat} />
            {rapport.periode && <span>{rapport.periode}</span>}
            {!rapport.mien && <span>par {rapport.auteur}</span>}
            {rapport.points !== null && (
              <span className="font-bold text-ink">+{rapport.points} points</span>
            )}
            {rapport.doublon_de && <span>Lié à {rapport.doublon_de} (doublon, sans point)</span>}
            {rapport.doublons.length > 0 && (
              <span>Doublons liés à ce rapport : {rapport.doublons.join(", ")}</span>
            )}
          </div>
          {rapport.doublons_probables.length > 0 && rapport.etat !== "approuve" && (
            <p className="mt-3 rounded-2xl bg-sun/25 p-3 text-sm font-semibold ring-1 ring-sun">
              {rapport.modele === "activite"
                ? "Un rapport du même jour et du même type existe déjà"
                : rapport.modele === "mensuel"
                  ? "Tu as déjà un rapport mensuel pour ce mois"
                  : "Tu as déjà un bilan pour ce semestre"}{" "}
              : {rapport.doublons_probables.join(", ")}. L'équipe le vérifiera ; un doublon ne
              rapporte pas de points.
            </p>
          )}
        </header>

        {rapport.historique.length > 0 && (
          <section className="rounded-3xl bg-card p-5 shadow-card">
            <h2 className="font-display text-lg text-logo-blue">Décisions de l'équipe</h2>
            <ul className="mt-2 space-y-1 text-sm">
              {rapport.historique.map((d, i) => (
                <li key={i}>
                  <strong>{DECISIONS[d.decision] ?? d.decision}</strong> le{" "}
                  {dateCourte(d.decide_le)} (version {d.version})
                  {d.motif && <span className="text-muted-foreground"> : {d.motif}</span>}
                </li>
              ))}
            </ul>
          </section>
        )}

        {rapport.modifiable ? (
          <FormulaireRapport
            key={rapport.id}
            rapport={rapport}
            axes={axes}
            types={types}
            semestres={semestres}
            activites={activites}
            evenements={evenements}
            onEnregistre={(enregistre) => setAxe(enregistre.axe)}
          />
        ) : (
          <section className="space-y-4 rounded-3xl bg-card p-5 shadow-card">
            <ChampsRapport
              modele={rapport.modele}
              donnees={rapport.donnees}
              axe={rapport.axe?.libelle}
              documents={rapport.documents}
              urlDocument={(piece) => urlDocumentRapport(rapport.id, piece)}
            />
            {rapport.photos.length > 0 && (
              <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                {rapport.photos.map((p) => (
                  <li key={p.id}>
                    <a
                      href={urlPhotoRapport(rapport.id, p.id, "grande")}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <img
                        src={urlPhotoRapport(rapport.id, p.id, "vignette")}
                        alt={p.legende ?? "Photo de l'activité"}
                        className="aspect-[4/3] w-full rounded-xl object-cover"
                        loading="lazy"
                      />
                    </a>
                  </li>
                ))}
              </ul>
            )}
            {rapport.etat === "approuve" && (
              <a
                href={urlPdfRapport(rapport.id)}
                download
                className="inline-flex items-center gap-2 font-bold text-logo-blue hover:underline"
              >
                <Download className="size-4" /> Télécharger le rapport en PDF
              </a>
            )}
          </section>
        )}
      </div>
    </main>
  );
}
