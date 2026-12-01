import { createFileRoute, Link, redirect, useRouter } from "@tanstack/react-router";
import { Lock, Search } from "lucide-react";
import { useState } from "react";

import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { peut } from "@/lib/admin";
import {
  adminChargerForums,
  adminChargerSignalementsForums,
  adminClasserMessageForum,
  adminRetirerMessageForum,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  type AdminMoi,
  type SignalementForum,
  type VisibiliteForum,
} from "@/lib/api/client";
import { dateCourte, dateHeure } from "@/lib/dates";
import { ETATS_FORUM } from "@/lib/forums";

type Recherche = {
  onglet?: "signalements";
  visibilite?: VisibiliteForum;
  q?: string;
  page?: number;
};

// Les forums pour l'équipe (spec 058). La liste ne montre aucun message : les lire s'inscrit au journal, et l'onglet
// des signalements, qui en montre, ne se charge que si on l'ouvre.
export const Route = createFileRoute("/_connecte/admin/forums/")({
  validateSearch: (search: Record<string, unknown>): Recherche => {
    const resultat: Recherche = {};
    if (search["onglet"] === "signalements") resultat.onglet = "signalements";
    if (search["visibilite"] === "prive" || search["visibilite"] === "public")
      resultat.visibilite = search["visibilite"];
    if (typeof search["q"] === "string" && search["q"].trim())
      resultat.q = search["q"].trim().slice(0, 100);
    const page = Number(search["page"]);
    if (Number.isInteger(page) && page > 1) resultat.page = page;
    return resultat;
  },
  beforeLoad: ({ context }) => {
    if (!peut(context.admin, "forums", "consulter")) throw redirect({ to: "/admin" });
  },
  gcTime: 0,
  loaderDeps: ({ search }) => search,
  loader: async ({ deps }) => {
    const [forums, signalements] = await Promise.all([
      adminChargerForums({
        ...(deps.visibilite ? { visibilite: deps.visibilite } : {}),
        ...(deps.q ? { recherche: deps.q } : {}),
        page: deps.page ?? 1,
      }),
      deps.onglet === "signalements" ? adminChargerSignalementsForums() : Promise.resolve(null),
    ]);
    return { forums, signalements };
  },
  head: () => ({
    meta: [{ title: "Forums — Administration" }, { name: "robots", content: "noindex" }],
  }),
  errorComponent: ServiceIndisponible,
  component: ForumsAdmin,
});

const ongletCls = (actif: boolean) =>
  `inline-flex h-11 items-center rounded-full px-5 text-sm font-bold ${actif ? "bg-logo-blue text-white" : "bg-white text-logo-blue ring-1 ring-border"}`;

function ForumsAdmin() {
  const { forums, signalements } = Route.useLoaderData();
  const { admin } = Route.useRouteContext();
  const recherche = Route.useSearch();
  const naviguer = Route.useNavigate();
  const [q, setQ] = useState(recherche.q ?? "");

  return (
    <div className="space-y-6">
      <EnTeteAdmin sur="Vie des clubs" bleu="Les" vert="forums">
        Les forums publics et leurs messages se décident dans la file de modération. Lire les
        messages d'un forum privé est inscrit au journal.
      </EnTeteAdmin>

      <nav aria-label="Onglets" className="flex flex-wrap gap-2">
        <Link to="/admin/forums" search={{}} className={ongletCls(!signalements)}>
          Forums
        </Link>
        <Link
          to="/admin/forums"
          search={{ onglet: "signalements" }}
          className={ongletCls(Boolean(signalements))}
        >
          Signalements ({forums.signalements_en_attente})
        </Link>
      </nav>

      {signalements ? (
        <Signalements
          signalements={signalements}
          decideur={peut(admin, "forums", "modifier")}
          admin={admin}
          depublieur={peut(admin, "moderation", "depublier")}
        />
      ) : (
        <>
          <form
            className="flex flex-wrap gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void naviguer({
                search: ({ visibilite }) => ({
                  ...(visibilite ? { visibilite } : {}),
                  ...(q.trim() ? { q: q.trim() } : {}),
                }),
              });
            }}
          >
            <select
              aria-label="Visibilité"
              value={recherche.visibilite ?? ""}
              onChange={(e) =>
                void naviguer({
                  search: {
                    ...(e.target.value ? { visibilite: e.target.value as VisibiliteForum } : {}),
                    ...(recherche.q ? { q: recherche.q } : {}),
                  },
                })
              }
              className="h-11 rounded-full border bg-white px-4 text-sm font-bold"
            >
              <option value="">Tous les forums</option>
              <option value="prive">Forums privés</option>
              <option value="public">Forums publics</option>
            </select>
            <label className="relative min-w-0 flex-1">
              <span className="sr-only">Chercher par nom de club</span>
              <Search
                aria-hidden
                className="absolute left-4 top-3.5 size-4 text-muted-foreground"
              />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Nom du club"
                maxLength={100}
                className="h-11 w-full rounded-full border bg-white pl-10 pr-4 text-sm font-semibold"
              />
            </label>
            <Button type="submit" className="h-11 rounded-full px-5 font-bold">
              Chercher
            </Button>
          </form>
          {forums.forums.length === 0 ? (
            <p className="rounded-[1.75rem] border border-dashed p-8 text-center font-semibold text-muted-foreground">
              Aucun forum.
            </p>
          ) : (
            <ul className="grid gap-3">
              {forums.forums.map((f) => (
                <li key={f.id}>
                  <Link
                    to="/admin/forums/$id"
                    params={{ id: f.id }}
                    className="block rounded-2xl bg-white p-4 shadow-card ring-1 ring-border hover:ring-logo-blue"
                  >
                    <span className="flex flex-wrap items-center gap-2 text-xs font-extrabold uppercase">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 ${f.visibilite === "prive" ? "bg-sun/30" : "bg-mist text-logo-blue"}`}
                      >
                        {f.visibilite === "prive" && <Lock aria-hidden className="size-3" />}
                        {f.visibilite === "prive" ? "Privé" : "Public"}
                      </span>
                      <span className="rounded-full bg-muted px-2.5 py-0.5">
                        {f.en_ligne || f.etat === "retire" ? ETATS_FORUM[f.etat] : "Hors ligne"}
                      </span>
                      {f.signalements > 0 && (
                        <span className="rounded-full bg-logo-red px-2.5 py-0.5 text-white">
                          {f.signalements} signalement{f.signalements > 1 ? "s" : ""}
                        </span>
                      )}
                    </span>
                    <span className="mt-2 block break-words text-lg font-extrabold">{f.titre}</span>
                    <span className="block text-sm font-semibold text-muted-foreground">
                      {f.club} · {f.messages} message{f.messages > 1 ? "s" : ""} · {f.participants}{" "}
                      participant{f.participants > 1 ? "s" : ""}
                      {f.dernier_message_le && ` · dernier le ${dateCourte(f.dernier_message_le)}`}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          {forums.pages > 1 && (
            <nav aria-label="Pages" className="flex items-center gap-4 text-sm">
              {forums.page > 1 && (
                <Link
                  to="/admin/forums"
                  search={{ ...recherche, page: forums.page - 1 }}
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
                  to="/admin/forums"
                  search={{ ...recherche, page: forums.page + 1 }}
                  className="font-bold text-logo-blue"
                >
                  Suivants
                </Link>
              )}
            </nav>
          )}
        </>
      )}
    </div>
  );
}

function Signalements({
  signalements,
  decideur,
  depublieur,
  admin,
}: {
  signalements: SignalementForum[];
  decideur: boolean;
  depublieur: boolean;
  admin: AdminMoi;
}) {
  const router = useRouter();
  const [retrait, setRetrait] = useState<SignalementForum | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  async function classer(s: SignalementForum) {
    setErreur(null);
    setEnCours(true);
    try {
      await adminClasserMessageForum(s.cible_id);
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      await router.invalidate();
      setEnCours(false);
    }
  }

  return (
    <>
      {erreur && (
        <Alert variant="destructive">
          <AlertDescription>{erreur}</AlertDescription>
        </Alert>
      )}
      {signalements.length === 0 && (
        <p className="rounded-[1.75rem] border border-dashed p-8 text-center font-semibold text-muted-foreground">
          Aucun message signalé.
        </p>
      )}
      <ul className="grid gap-4">
        {signalements.map((s) => (
          <li key={s.cible_id} className="rounded-2xl bg-white p-5 shadow-card ring-1 ring-border">
            <p className="text-sm font-semibold text-muted-foreground">
              <Link
                to="/admin/forums/$id"
                params={{ id: s.forum_id }}
                className="font-bold text-logo-blue underline-offset-4 hover:underline"
              >
                {s.forum}
              </Link>{" "}
              · {s.visibilite === "prive" ? "privé" : "public"} · signalé {s.nombre} fois, la
              première le {dateHeure(s.signale_le)}
            </p>
            <p className="mt-2 font-bold">
              {s.auteur}
              {s.role && ` · ${s.role === "eleve" ? "élève" : "encadreur"}`}
            </p>
            <p className="mt-1 whitespace-pre-line break-words rounded-xl bg-muted/50 p-3">
              {s.texte}
            </p>
            <ul className="mt-2 list-disc pl-5 text-sm font-semibold">
              {s.motifs.map((motif, i) => (
                <li key={i} className="break-words">
                  {motif}
                </li>
              ))}
            </ul>
            <div className="mt-3 flex flex-wrap gap-2">
              {decideur && (
                <Button
                  variant="outline"
                  className="h-11 rounded-full px-5 font-bold"
                  disabled={enCours}
                  onClick={() => void classer(s)}
                >
                  {s.cible === "message" ? "Rétablir le message" : "Classer le signalement"}
                </Button>
              )}
              {decideur && s.cible === "message" && (
                <Button
                  className="h-11 rounded-full bg-logo-red px-5 font-bold hover:bg-logo-red/90"
                  disabled={enCours}
                  onClick={() => setRetrait(s)}
                >
                  Retirer le message
                </Button>
              )}
              {s.cible === "contenu" && depublieur && (
                <Link
                  to="/admin/moderation"
                  search={{ type: "message_forum", etat: "publie" }}
                  className="inline-flex h-11 items-center rounded-full bg-logo-red px-5 text-sm font-bold text-white"
                >
                  Le retirer du site, dans la modération
                </Link>
              )}
              {s.cible === "contenu" && admin.perimetre_dre && (
                <p className="w-full text-sm font-medium text-muted-foreground">
                  Un message public se modère dans la DRE de son auteur : s'il n'est pas dans ta
                  file, transmets-le au niveau national.
                </p>
              )}
            </div>
          </li>
        ))}
      </ul>
      <DialogueMotif
        ouvert={retrait !== null}
        onOuvert={(o) => !o && setRetrait(null)}
        titre="Retirer ce message"
        description="Plus personne ne le lira dans le club. Son auteur reçoit ton motif."
        bouton="Retirer le message"
        danger
        onConfirme={async (motif) => {
          await adminRetirerMessageForum(
            retrait!.cible_id,
            motif,
            retrait!.masque ? "masque" : "visible",
          );
          await router.invalidate();
        }}
      />
    </>
  );
}
