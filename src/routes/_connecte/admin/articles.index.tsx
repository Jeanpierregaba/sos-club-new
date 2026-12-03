import { createFileRoute, Link, useRouter } from "@tanstack/react-router";
import { PenLine, Plus, Star } from "lucide-react";
import { useState } from "react";
import { z } from "zod";

import { EtatContenu } from "@/components/articles/EtatContenu";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { dateHeure, peutNational } from "@/lib/admin";
import {
  chargerArticlesEquipe,
  chargerAxes,
  choisirUne,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  retirerUne,
} from "@/lib/api/client";

const ETATS_FILTRE = [
  { valeur: "", libelle: "Tous" },
  { valeur: "brouillon", libelle: "Brouillons" },
  { valeur: "en_attente", libelle: "En relecture" },
  { valeur: "publie", libelle: "Publiés" },
  { valeur: "depublie", libelle: "Retirés du site" },
] as const;

const recherche = z.object({
  etat: z.enum(["brouillon", "en_attente", "publie", "depublie"]).optional().catch(undefined),
});

export const Route = createFileRoute("/_connecte/admin/articles/")({
  validateSearch: recherche,
  loaderDeps: ({ search }) => ({ etat: search.etat }),
  loader: async ({ deps }) => {
    const [liste, axes] = await Promise.all([chargerArticlesEquipe(deps.etat), chargerAxes()]);
    return { liste, axes };
  },
  gcTime: 0,
  head: () => ({ meta: [{ title: "Articles de l'équipe — Administration" }] }),
  errorComponent: ServiceIndisponible,
  component: ListeArticles,
});

const NATURES = {
  article: "Article d'un membre",
  actualite: "Actualité de club",
  equipe: "Équipe",
};

function ListeArticles() {
  const { liste, axes } = Route.useLoaderData();
  const { etat } = Route.useSearch();
  const { admin } = Route.useRouteContext();
  const router = useRouter();
  const approbateur = peutNational(admin, "contenus", "approuver");
  const [adresse, setAdresse] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const libelleAxe = (code: string | null) => axes.find((a) => a.code === code)?.libelle ?? "";

  async function agir(action: () => Promise<void>) {
    setErreur(null);
    setEnCours(true);
    try {
      await action();
      await router.invalidate();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  }

  // On colle l'adresse d'un article publié, ou son lien complet : seule la fin compte.
  const adresseDe = (saisie: string) =>
    saisie
      .trim()
      .replace(/[?#].*$/, "")
      .replace(/\/+$/, "")
      .split("/")
      .pop() ?? "";

  return (
    <div className="space-y-6">
      <section aria-labelledby="titre-une" className="rounded-3xl bg-card p-5 shadow-card sm:p-6">
        <h2 id="titre-une" className="flex items-center gap-2 font-display text-xl text-ink">
          <Star className="size-5 text-sun" /> À la une
        </h2>
        {liste.une ? (
          <p className="mt-2">
            <a
              href={`/articles/${liste.une.adresse}`}
              className="font-bold text-logo-blue underline-offset-4 hover:underline"
            >
              {liste.une.titre}
            </a>{" "}
            <span className="text-sm text-muted-foreground">({NATURES[liste.une.nature]})</span>
          </p>
        ) : (
          <p className="mt-2 text-sm text-muted-foreground">
            Aucun article choisi : l'accueil et le magazine montrent le dernier article publié.
          </p>
        )}
        {approbateur && (
          <div className="mt-4 space-y-3">
            <form
              className="flex flex-col gap-2 sm:flex-row sm:items-end"
              onSubmit={(e) => {
                e.preventDefault();
                void agir(async () => {
                  await choisirUne(adresseDe(adresse));
                  setAdresse("");
                });
              }}
            >
              <div className="flex-1 space-y-1.5">
                <Label htmlFor="adresse-une">Adresse ou lien d'un article publié</Label>
                <Input
                  id="adresse-une"
                  value={adresse}
                  maxLength={300}
                  placeholder="Ex. : /articles/le-lavage-des-mains-au-lycee"
                  onChange={(e) => setAdresse(e.target.value)}
                  className="h-11"
                />
              </div>
              <Button
                type="submit"
                className="h-11 rounded-full px-5 font-bold"
                disabled={enCours || !adresseDe(adresse)}
              >
                Mettre à la une
              </Button>
            </form>
            <p className="text-xs text-muted-foreground">
              Tout article publié peut être à la une : celui d'un élève, d'un encadrant, d'un club
              ou de l'équipe.
            </p>
            {liste.une && (
              <Button
                variant="ghost"
                className="h-11 rounded-full px-4 font-bold text-logo-red"
                disabled={enCours}
                onClick={() => void agir(retirerUne)}
              >
                Retirer le choix
              </Button>
            )}
          </div>
        )}
        {erreur && (
          <Alert variant="destructive" className="mt-3">
            <AlertDescription>{erreur}</AlertDescription>
          </Alert>
        )}
      </section>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <nav aria-label="Filtrer par état" className="flex flex-wrap gap-2">
          {ETATS_FILTRE.map((f) => {
            const actif = (etat ?? "") === f.valeur;
            return (
              <Link
                key={f.valeur}
                to="/admin/articles"
                search={f.valeur ? { etat: f.valeur } : {}}
                aria-current={actif ? "page" : undefined}
                className={`rounded-full px-4 py-2 text-sm font-bold ${actif ? "bg-logo-blue text-white" : "bg-mist-soft text-ink"}`}
              >
                {f.libelle}
              </Link>
            );
          })}
        </nav>
        {peutNational(admin, "contenus", "creer") && (
          <Button asChild className="h-11 rounded-full px-5 font-bold">
            <Link to="/admin/articles/nouveau">
              <Plus className="size-4" /> Écrire un article
            </Link>
          </Button>
        )}
      </div>

      {liste.articles.length === 0 ? (
        <p className="rounded-3xl bg-card p-6 text-muted-foreground shadow-card">
          Aucun article {etat ? "dans cet état" : "de l'équipe pour l'instant"}.
        </p>
      ) : (
        <ul className="divide-y rounded-3xl bg-card shadow-card">
          {liste.articles.map((a) => (
            <li key={a.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4 sm:px-6">
              <div className="min-w-0 flex-1">
                <Link
                  to="/admin/articles/$id"
                  params={{ id: a.id }}
                  className="font-bold text-ink underline-offset-4 hover:underline"
                >
                  {a.titre}
                </Link>
                <p className="text-sm text-muted-foreground">
                  {libelleAxe(a.axe_code)} · modifié le {dateHeure(a.modifie_le)}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {a.a_la_une && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-sun px-2.5 py-0.5 text-xs font-bold text-ink">
                    <Star className="size-3.5" /> À la une
                  </span>
                )}
                <EtatContenu etat={a.etat} enLigne={a.en_ligne} />
                <Link
                  to="/admin/articles/$id"
                  params={{ id: a.id }}
                  aria-label={`Ouvrir « ${a.titre} »`}
                  className="inline-flex size-10 items-center justify-center rounded-full text-logo-blue hover:bg-mist-soft"
                >
                  <PenLine className="size-4" />
                </Link>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
