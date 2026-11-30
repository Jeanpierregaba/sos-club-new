import { createFileRoute, redirect } from "@tanstack/react-router";

import { PageSiteOfficiel } from "@/components/PageSiteOfficiel";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { chargerEtatSite } from "@/lib/api/client";
import { m } from "@/paraglide/messages.js";

// Spec 054 : la page qui remplace la bêta (preprod). Sans annonce active, la garde de la racine renvoie à l'accueil.
export const Route = createFileRoute("/site-officiel")({
  // Jamais d'annonce sans la réponse de l'API : en prod, une API arrêtée ne doit pas l'afficher.
  loader: async () => {
    const adresse = (await chargerEtatSite()).site_officiel;
    if (!adresse) throw redirect({ to: "/" });
    return adresse;
  },
  errorComponent: ServiceIndisponible,
  gcTime: 0,
  head: () => ({
    meta: [{ title: m.officiel_meta() }, { name: "robots", content: "noindex" }],
  }),
  component: SiteOfficiel,
});

function SiteOfficiel() {
  return <PageSiteOfficiel adresse={Route.useLoaderData()} />;
}
