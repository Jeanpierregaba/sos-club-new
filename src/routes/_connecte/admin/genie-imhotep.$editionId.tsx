import { createFileRoute, Link, useRouter } from "@tanstack/react-router";
import { AlertTriangle, ArrowLeft, Download, Lock } from "lucide-react";
import { useState } from "react";

import { DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { DetailInscription } from "@/components/genie-imhotep/DetailInscription";
import { PrimesEdition } from "@/components/genie-imhotep/PrimesEdition";
import { RencontresEdition } from "@/components/genie-imhotep/RencontresEdition";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { peut, peutNational } from "@/lib/admin";
import {
  chargerEditionGenie,
  chargerInscriptionGenie,
  chargerInscriptionsGenie,
  chargerPrimesGenie,
  chargerResultatsGenie,
  cloreEditionGenie,
  ErreurApi,
  exporterInscriptionsGenie,
  MESSAGE_INDISPONIBLE,
  type EtatInscriptionGenie,
} from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";
import { ETATS_INSCRIPTION } from "@/lib/genie-imhotep";

type Onglet = "rencontres" | "primes";
type Recherche = { etat?: EtatInscriptionGenie; fiche?: string; onglet?: Onglet };
const ETATS = ["envoyee", "a_corriger", "validee"] as const;
const ONGLETS: { onglet?: Onglet; libelle: string }[] = [
  { libelle: "Inscriptions" },
  { onglet: "rencontres", libelle: "Rencontres" },
  { onglet: "primes", libelle: "Joueurs primés" },
];

// Une édition (spec 068) : ses inscriptions, ses rencontres et ses joueurs primés, en trois onglets. Une DRE ne voit
// que les clubs de sa région. Les brouillons restent au club tant qu'ils ne sont pas envoyés.
export const Route = createFileRoute("/_connecte/admin/genie-imhotep/$editionId")({
  validateSearch: (search: Record<string, unknown>): Recherche => {
    const resultat: Recherche = {};
    const etat = search["etat"];
    if (typeof etat === "string" && (ETATS as readonly string[]).includes(etat))
      resultat.etat = etat as EtatInscriptionGenie;
    if (typeof search["fiche"] === "string") resultat.fiche = search["fiche"];
    if (search["onglet"] === "rencontres" || search["onglet"] === "primes")
      resultat.onglet = search["onglet"];
    return resultat;
  },
  gcTime: 0,
  loaderDeps: ({ search }) => ({ fiche: search.fiche, onglet: search.onglet }),
  loader: async ({ params, deps }) => {
    const id = params.editionId;
    const [edition, { inscriptions }, fiche, resultats, primes] = await Promise.all([
      chargerEditionGenie(id),
      chargerInscriptionsGenie(id),
      deps.fiche ? chargerInscriptionGenie(deps.fiche).catch(() => null) : Promise.resolve(null),
      deps.onglet === "rencontres" ? chargerResultatsGenie(id) : Promise.resolve(null),
      deps.onglet === "primes" ? chargerPrimesGenie(id) : Promise.resolve(null),
    ]);
    return { edition, inscriptions, fiche, resultats, primes };
  },
  head: () => ({
    meta: [
      { title: "Édition Génie Imhotep — Administration" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  component: EditionAdmin,
});

const filtreCls = (actif: boolean) =>
  `inline-flex h-10 items-center rounded-full px-4 text-sm font-bold ${actif ? "bg-night text-white" : "bg-white ring-1 ring-border"}`;

function EditionAdmin() {
  const { edition, inscriptions, fiche, resultats, primes } = Route.useLoaderData();
  const { admin } = Route.useRouteContext();
  const recherche = Route.useSearch();
  const router = useRouter();
  const [erreurExport, setErreurExport] = useState<string | null>(null);
  const [cloture, setCloture] = useState(false);
  const organisateur = peutNational(admin, "genie_imhotep", "modifier");
  const close = edition.close_le !== null;
  const onglet = recherche.onglet;
  const visibles = recherche.etat
    ? inscriptions.filter((i) => i.etat === recherche.etat)
    : inscriptions;

  const exporter = async () => {
    setErreurExport(null);
    try {
      const fichier = await exporterInscriptionsGenie(edition.id);
      const lien = document.createElement("a");
      lien.href = URL.createObjectURL(fichier);
      lien.download = `genie-imhotep-${edition.annee_scolaire}-inscriptions.csv`;
      lien.click();
      setTimeout(() => URL.revokeObjectURL(lien.href), 60_000);
    } catch (e) {
      setErreurExport(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    }
  };

  return (
    <div className="space-y-6">
      <Link
        to="/admin/genie-imhotep"
        className="inline-flex items-center gap-2 text-sm font-bold text-logo-blue hover:underline"
      >
        <ArrowLeft className="size-4" /> Toutes les éditions
      </Link>
      <EnTeteAdmin
        sur={`Génie Imhotep · ${edition.annee_scolaire}`}
        bleu={`${edition.numero}e édition :`}
        vert={
          onglet === "rencontres" ? "rencontres" : onglet === "primes" ? "primés" : "inscriptions"
        }
        actions={
          <>
            {peut(admin, "genie_imhotep", "exporter") && !onglet && (
              <Button variant="outline" onClick={() => void exporter()}>
                <Download className="size-4" /> Exporter les participants (CSV)
              </Button>
            )}
            {organisateur && !close && edition.champion && (
              <Button variant="outline" onClick={() => setCloture(true)}>
                <Lock className="size-4" /> Clore l'édition
              </Button>
            )}
          </>
        }
      >
        {edition.inscriptions_du && edition.inscriptions_au
          ? `Inscriptions du ${dateCourte(edition.inscriptions_du)} au ${dateCourte(edition.inscriptions_au)}${edition.ouverte ? ", ouvertes en ce moment" : ""}.`
          : "Les dates d'inscription ne sont pas encore fixées."}
        {edition.champion && ` Champion : ${edition.champion}.`}
        {close && " Édition close : plus rien ne change."}
        {admin.perimetre_dre && " Tu vois les clubs de ta DRE."}
      </EnTeteAdmin>

      {erreurExport && (
        <Alert variant="destructive">
          <AlertDescription>{erreurExport}</AlertDescription>
        </Alert>
      )}

      <nav aria-label="Onglets de l'édition" className="flex flex-wrap gap-1 border-b">
        {ONGLETS.map((o) => (
          <Link
            key={o.libelle}
            to="."
            search={o.onglet ? { onglet: o.onglet } : {}}
            aria-current={onglet === o.onglet ? "page" : undefined}
            className={`-mb-px border-b-2 px-4 py-2 text-sm font-bold ${onglet === o.onglet ? "border-logo-blue text-logo-blue" : "border-transparent text-muted-foreground hover:text-ink"}`}
          >
            {o.libelle}
          </Link>
        ))}
      </nav>

      {resultats && (
        <RencontresEdition
          editionId={edition.id}
          resultats={resultats}
          saisisseur={peut(admin, "genie_imhotep", "modifier")}
          national={organisateur}
          close={close}
          onChange={() => router.invalidate()}
        />
      )}
      {primes && (
        <PrimesEdition
          editionId={edition.id}
          primes={primes}
          organisateur={organisateur}
          close={close}
          onChange={() => router.invalidate()}
        />
      )}
      {!onglet && (
        <>
          <nav aria-label="Filtrer par état" className="flex flex-wrap gap-2">
            <Link to="." search={{}} className={filtreCls(!recherche.etat)}>
              Toutes ({inscriptions.length})
            </Link>
            {ETATS.map((etat) => (
              <Link
                key={etat}
                to="."
                search={{ etat }}
                className={filtreCls(recherche.etat === etat)}
              >
                {ETATS_INSCRIPTION[etat].libelle} (
                {inscriptions.filter((i) => i.etat === etat).length})
              </Link>
            ))}
          </nav>

          <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
            <section aria-label="Inscriptions des clubs">
              {visibles.length === 0 ? (
                <p className="rounded-3xl bg-white p-6 font-medium text-muted-foreground ring-1 ring-border">
                  Aucune inscription envoyée{recherche.etat ? " dans cet état" : " pour l'instant"}.
                </p>
              ) : (
                <ul className="grid gap-3">
                  {visibles.map((i) => {
                    const etat = ETATS_INSCRIPTION[i.etat];
                    const choisie = fiche?.id === i.id;
                    return (
                      <li key={i.id}>
                        <Link
                          to="."
                          search={{
                            ...(recherche.etat ? { etat: recherche.etat } : {}),
                            fiche: i.id,
                          }}
                          aria-current={choisie ? "true" : undefined}
                          className={`block rounded-2xl bg-white p-4 transition ${choisie ? "ring-2 ring-logo-blue" : "ring-1 ring-border hover:ring-night/30"}`}
                        >
                          <span className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-bold text-logo-blue">{i.club}</span>
                            <span
                              className={`rounded-full px-3 py-0.5 text-xs font-extrabold ${etat.classe}`}
                            >
                              {etat.libelle}
                            </span>
                          </span>
                          <span className="mt-1 block text-sm font-medium text-muted-foreground">
                            {i.etablissement} · DRE {i.dre}
                          </span>
                          <span className="mt-1 flex flex-wrap items-center gap-x-3 text-sm font-medium">
                            {i.titulaires} titulaires · {i.remplacants} remplaçants · {i.encadrants}{" "}
                            encadrant{i.encadrants > 1 ? "s" : ""}
                            {i.signalements > 0 && (
                              <span className="inline-flex items-center gap-1 font-bold text-logo-red">
                                <AlertTriangle className="size-4" aria-hidden /> à vérifier
                              </span>
                            )}
                          </span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>

            {fiche ? (
              <DetailInscription
                key={`${fiche.id}-${fiche.version}`}
                inscription={fiche}
                decideur={peut(admin, "genie_imhotep", "approuver")}
                close={close}
                onDecision={() => router.invalidate()}
              />
            ) : (
              recherche.fiche === undefined &&
              visibles.length > 0 && (
                <p className="hidden rounded-3xl border-2 border-dashed p-6 font-medium text-muted-foreground xl:block">
                  Choisis un club pour lire sa fiche.
                </p>
              )
            )}
          </div>
        </>
      )}

      <DialogueFormulaire
        ouvert={cloture}
        onOuvert={setCloture}
        titre="Clore l'édition ?"
        description={`Champion : ${edition.champion}. Une édition close ne change plus : ni rencontre, ni primé.`}
        bouton="Clore l'édition"
        danger
        onEnvoie={async () => {
          await cloreEditionGenie(edition.id, edition.version);
          await router.invalidate();
        }}
      />
    </div>
  );
}
