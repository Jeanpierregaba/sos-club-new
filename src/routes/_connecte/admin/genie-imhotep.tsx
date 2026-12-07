import { createFileRoute, Outlet, redirect } from "@tanstack/react-router";

import { peut } from "@/lib/admin";

// Le Championnat national Génie Imhotep (spec 068) : éditions, inscriptions des clubs, puis résultats.
export const Route = createFileRoute("/_connecte/admin/genie-imhotep")({
  beforeLoad: ({ context }) => {
    if (!peut(context.admin, "genie_imhotep", "consulter")) throw redirect({ to: "/admin" });
  },
  component: Outlet,
});
