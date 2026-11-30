import { createFileRoute } from "@tanstack/react-router";

import { PageSiteOfficiel } from "@/components/PageSiteOfficiel";
import { chargerEtatSite } from "@/lib/api/client";
import { m } from "@/paraglide/messages.js";

// Spec 054 : la page qui remplace la bêta (preprod). Sans annonce active, la garde de la racine renvoie à l'accueil.
export const Route = createFileRoute("/site-officiel")({
  loader: async () => (await chargerEtatSite().catch(() => null))?.site_officiel ?? undefined,
  gcTime: 0,
  head: () => ({
    meta: [{ title: m.officiel_meta() }, { name: "robots", content: "noindex" }],
  }),
  component: SiteOfficiel,
});

function SiteOfficiel() {
  return <PageSiteOfficiel adresse={Route.useLoaderData()} />;
}
