import { createFileRoute, Link, redirect } from "@tanstack/react-router";
import { ArrowLeft } from "lucide-react";

import { FormulaireRole } from "@/components/admin/collaborateurs/FormulaireRole";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { chargerRole } from "@/lib/api/client";

const UUID = /^[0-9a-f-]{36}$/i;

export const Route = createFileRoute("/_connecte/admin/collaborateurs/roles/$id")({
  beforeLoad: ({ context, params }) => {
    if (!context.admin.super_admin) throw redirect({ to: "/admin" });
    if (params.id !== "nouveau" && !UUID.test(params.id))
      throw redirect({ to: "/admin/collaborateurs/roles" });
  },
  // Le rôle à dupliquer, pour un nouveau rôle.
  validateSearch: (s: Record<string, unknown>): { modele?: string } =>
    typeof s["modele"] === "string" && UUID.test(s["modele"]) ? { modele: s["modele"] } : {},
  loaderDeps: ({ search }) => ({ modele: search.modele }),
  loader: async ({ params, deps }) => ({
    role: params.id === "nouveau" ? null : await chargerRole(params.id),
    modele: params.id === "nouveau" && deps.modele ? await chargerRole(deps.modele) : null,
  }),
  gcTime: 0,
  errorComponent: ServiceIndisponible,
  component: PageRole,
});

function PageRole() {
  const { catalogue } = Route.useRouteContext();
  const { role, modele } = Route.useLoaderData();
  return (
    <div className="space-y-6">
      <Link
        to="/admin/collaborateurs/roles"
        className="inline-flex items-center gap-1.5 text-sm font-bold text-logo-blue hover:underline"
      >
        <ArrowLeft className="size-4" /> Tous les rôles
      </Link>
      <FormulaireRole
        key={role ? `${role.id}-${role.version}` : `nouveau-${modele?.id}`}
        role={role}
        modele={modele}
        catalogue={catalogue}
      />
    </div>
  );
}
