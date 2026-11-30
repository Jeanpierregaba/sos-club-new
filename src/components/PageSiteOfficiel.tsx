import { ExternalLink } from "lucide-react";
import type { MouseEvent } from "react";

import logo from "@/assets/logo.webp";
import mascottesEquipe from "@/assets/mascottes-equipe.webp";
import { Button } from "@/components/ui/button";
import { deconnecter } from "@/lib/api/client";
import { lien } from "@/lib/langues";
import { m } from "@/paraglide/messages.js";

// Page qui remplace la bêta quand l'annonce du site officiel est active (spec 054, preprod seulement).
export function PageSiteOfficiel({ adresse = "https://clubsante.org" }: { adresse?: string }) {
  // Un compte ordinaire encore connecté serait renvoyé ici par /connexion : on ferme d'abord sa session.
  const versConnexion = async (e: MouseEvent<HTMLAnchorElement>) => {
    e.preventDefault();
    const { href } = e.currentTarget;
    await deconnecter().catch(() => undefined);
    window.location.assign(href);
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-carnet px-4 py-10">
      <div className="w-full max-w-lg text-center">
        <img
          src={logo}
          alt="Club Santé SOS Docteur TV"
          width={1014}
          height={195}
          className="mx-auto h-11 w-auto"
        />

        <section className="mt-8 rounded-3xl bg-white p-6 shadow-card ring-1 ring-border sm:p-10">
          <p className="flex items-center justify-center gap-3 text-xs font-extrabold uppercase tracking-widest text-logo-red">
            <span className="h-1 w-6 rounded-full bg-primary" />
            {m.officiel_sur()}
          </p>
          <h1 className="mt-3 text-3xl leading-tight text-logo-blue sm:text-4xl">
            {m.officiel_titre_1()} <span className="text-primary">{m.officiel_titre_2()}</span>
          </h1>
          <p className="mt-3 text-lg font-medium text-muted-foreground">{m.officiel_texte()}</p>
          <div className="mt-6 flex justify-center">
            <Button asChild className="btn-fx h-12 rounded-full px-6 text-base font-bold">
              <a href={adresse}>
                {m.officiel_bouton()} <ExternalLink aria-hidden className="size-4" />
              </a>
            </Button>
          </div>
          <p className="mt-4 text-sm font-medium text-muted-foreground">{m.officiel_compte()}</p>
          <img
            src={mascottesEquipe}
            alt={m.officiel_alt()}
            width={1122}
            height={1402}
            className="mx-auto mt-6 w-full max-w-xs"
          />
        </section>

        <a
          href={lien("/connexion")}
          onClick={versConnexion}
          className="mt-6 inline-block text-sm font-bold text-logo-blue hover:underline"
        >
          {m.officiel_equipe()}
        </a>
      </div>
    </main>
  );
}
