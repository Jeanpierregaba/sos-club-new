import { createFileRoute, Link, redirect } from "@tanstack/react-router";
import { Copy, Pencil, Plus } from "lucide-react";

import { OngletsAcces } from "@/components/admin/collaborateurs/OngletsAcces";
import { BadgeActif } from "@/components/admin/DialogueFormulaire";
import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Button } from "@/components/ui/button";
import { listerCollaborateurs, listerRoles } from "@/lib/api/client";

export const Route = createFileRoute("/_connecte/admin/collaborateurs/roles/")({
  beforeLoad: ({ context }) => {
    if (!context.admin.super_admin) throw redirect({ to: "/admin" });
  },
  loader: async () => {
    const [roles, supers] = await Promise.all([
      listerRoles(),
      listerCollaborateurs({ role: "super_admin" }),
    ]);
    return { roles, nbSupers: supers.filter((c) => c.statut !== "revoque").length };
  },
  gcTime: 0,
  errorComponent: ServiceIndisponible,
  component: Roles,
});

const pluriel = (n: number, mot: string) => `${n} ${n > 1 ? `${mot}s` : mot}`;

function Roles() {
  const { roles, nbSupers } = Route.useLoaderData();
  return (
    <div className="space-y-6">
      <EnTeteAdmin
        sur="Gestion des accès"
        bleu="Les"
        vert="rôles"
        actions={
          <Button asChild className="btn-fx h-11 rounded-full px-5 font-bold">
            <Link to="/admin/collaborateurs/roles/$id" params={{ id: "nouveau" }}>
              <Plus className="size-4" /> Créer un rôle
            </Link>
          </Button>
        }
      >
        Un rôle rassemble des droits. Quand tu le modifies, les collaborateurs qui le suivent
        changent avec lui ; ceux qui sont sur mesure ne bougent pas.
      </EnTeteAdmin>
      <OngletsAcces />
      <ul className="grid gap-4 md:grid-cols-2">
        <li className="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-border">
          <h2 className="text-xl text-logo-blue">Super-administrateur</h2>
          <p className="mt-1 text-sm font-medium text-muted-foreground">
            Tous les droits, sur tout le territoire. Ce rôle ne se modifie pas : on le donne ou on
            le retire depuis la fiche d'un collaborateur.
          </p>
          <p className="mt-2 text-sm font-semibold">{pluriel(nbSupers, "collaborateur")}</p>
        </li>
        {roles.map((r) => (
          <li
            key={r.id}
            className="flex flex-col gap-3 rounded-3xl bg-white p-5 shadow-sm ring-1 ring-border"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <h2 className="min-w-0 break-words text-xl text-logo-blue">{r.nom}</h2>
                <BadgeActif actif={r.actif} />
              </div>
              {r.description && (
                <p className="mt-1 break-words text-sm font-medium text-muted-foreground">
                  {r.description}
                </p>
              )}
            </div>
            <p className="text-sm font-semibold">
              {pluriel(r.nb_suivent, "collaborateur")} {r.nb_suivent > 1 ? "le suivent" : "le suit"}
              {r.nb_sur_mesure > 0 && `, ${r.nb_sur_mesure} sur mesure`}
              <span className="block text-muted-foreground">
                {pluriel(r.nb_droits, "droit")}
                {r.nb_droits_sensibles > 0 &&
                  `, dont ${pluriel(r.nb_droits_sensibles, "sensible")}`}
              </span>
            </p>
            <div className="mt-auto flex flex-wrap gap-2">
              <Button asChild variant="outline" className="rounded-full font-bold">
                <Link
                  to="/admin/collaborateurs/roles/$id"
                  params={{ id: r.id }}
                  aria-label={`Modifier le rôle ${r.nom}`}
                >
                  <Pencil className="size-4" /> Modifier
                </Link>
              </Button>
              <Button asChild variant="outline" className="rounded-full font-bold">
                <Link
                  to="/admin/collaborateurs/roles/$id"
                  params={{ id: "nouveau" }}
                  search={{ modele: r.id }}
                  aria-label={`Dupliquer le rôle ${r.nom}`}
                >
                  <Copy className="size-4" /> Dupliquer
                </Link>
              </Button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
