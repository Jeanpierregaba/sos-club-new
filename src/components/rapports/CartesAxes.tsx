import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";

import type { CarteAxe } from "@/lib/api/client";
import { compteursAxe } from "@/lib/rapports";

// Une carte par axe (spec 056) : l'encadreur et le président choisissent l'axe, puis y déposent.
export function CartesAxes({ axes }: { axes: CarteAxe[] }) {
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {axes.map((axe) => {
        const compteurs = compteursAxe(axe);
        return (
          <li key={axe.code} className="min-w-0">
            <Link
              to="/rapports/axe/$code"
              params={{ code: axe.code }}
              className="flex h-full items-center gap-3 rounded-3xl bg-card p-4 shadow-card transition hover:-translate-y-0.5"
            >
              <span className="min-w-0 flex-1">
                <span className="block break-words font-bold text-logo-blue">{axe.libelle}</span>
                {compteurs && (
                  <span className="mt-1 block text-sm font-semibold text-muted-foreground">
                    {compteurs}
                  </span>
                )}
                {!axe.ouvert && (
                  <span className="mt-1 inline-block rounded-full bg-mist px-2 py-0.5 text-xs font-bold text-ink">
                    Axe fermé
                  </span>
                )}
              </span>
              <ChevronRight className="size-5 shrink-0 text-logo-blue" aria-hidden />
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
