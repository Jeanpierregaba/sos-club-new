import { createFileRoute, Outlet, redirect } from "@tanstack/react-router";

import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { peutNational } from "@/lib/admin";

// Articles de l'équipe nationale (spec 061) : niveau national seulement.
export const Route = createFileRoute("/_connecte/admin/articles")({
  beforeLoad: ({ context }) => {
    if (!peutNational(context.admin, "contenus", "consulter")) throw redirect({ to: "/admin" });
  },
  component: Articles,
});

function Articles() {
  return (
    <div className="space-y-6">
      <EnTeteAdmin sur="Magazine" bleu="Articles" vert="de l'équipe">
        Les articles de l'équipe nationale sont signés « Équipe nationale des Clubs Santé ». Avec le
        droit de publier, un article part en ligne sans relecture ; sinon, il passe par la file.
      </EnTeteAdmin>
      <Outlet />
    </div>
  );
}
