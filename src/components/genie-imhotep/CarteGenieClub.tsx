import { Link } from "@tanstack/react-router";
import { ArrowRight, Trophy } from "lucide-react";

import type { VueGenieClub } from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";
import { ETATS_INSCRIPTION } from "@/lib/genie-imhotep";

// La carte « Championnat Génie Imhotep » de Mon Club Santé (spec 068) : seulement quand les inscriptions sont ouvertes
// ou que le club a déjà une fiche.
export function CarteGenieClub({ vue }: { vue: VueGenieClub | null }) {
  if (!vue?.edition || (!vue.modifiable && !vue.inscription)) return null;
  const { edition, inscription } = vue;
  const etat = inscription ? ETATS_INSCRIPTION[inscription.etat] : null;
  return (
    <section className="mt-8 flex flex-wrap items-center justify-between gap-4 rounded-[1.75rem] bg-white p-5 shadow-card ring-1 ring-border md:p-6">
      <div className="flex items-start gap-4">
        <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-sun/40 text-logo-blue">
          <Trophy aria-hidden className="size-6" />
        </span>
        <div>
          <h2 className="text-xl text-logo-blue">Championnat national Génie Imhotep</h2>
          <p className="font-medium text-ink/80">
            {edition.numero}e édition.{" "}
            {inscription
              ? "La fiche d'inscription de ton club :"
              : edition.inscriptions_au
                ? `Inscriptions ouvertes jusqu'au ${dateCourte(edition.inscriptions_au)}.`
                : "Les inscriptions sont ouvertes."}
            {etat && (
              <span className={`ml-2 rounded-full px-2.5 py-0.5 text-sm font-bold ${etat.classe}`}>
                {etat.libelle}
              </span>
            )}
          </p>
        </div>
      </div>
      <Link
        to="/mon-club/genie-imhotep"
        className="inline-flex h-11 items-center gap-2 rounded-full bg-logo-blue px-5 text-sm font-bold text-white"
      >
        {inscription ? "Voir la fiche" : "Inscrire le club"}{" "}
        <ArrowRight aria-hidden className="size-4" />
      </Link>
    </section>
  );
}
