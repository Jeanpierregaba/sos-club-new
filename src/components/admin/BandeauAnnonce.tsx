import { Link } from "@tanstack/react-router";
import { Megaphone } from "lucide-react";

// Rappel à l'équipe que la bêta est remplacée par l'annonce du site officiel (spec 054, preprod seulement).
// `gerable` : il peut ouvrir la page de la maintenance et de l'annonce (spec 060).
export function BandeauAnnonce({ gerable }: { gerable: boolean }) {
  return (
    <div
      role="status"
      className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-sun/60 bg-sun/25 px-4 py-3 text-sm font-semibold text-ink sm:px-6 lg:px-10"
    >
      <Megaphone aria-hidden className="size-5 shrink-0 text-logo-red" />
      <span>
        L'annonce du site officiel est active : seuls l'équipe et les comptes de test utilisent la
        bêta.
      </span>
      {gerable && (
        <Link to="/admin/maintenance" className="font-bold text-logo-blue hover:underline">
          Gérer l'annonce
        </Link>
      )}
    </div>
  );
}
