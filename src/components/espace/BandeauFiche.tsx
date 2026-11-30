import { Link } from "@tanstack/react-router";
import { ClipboardList, Lock } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { EspaceEleve } from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";

const JOUR = 24 * 60 * 60 * 1000;

// La fiche d'adhésion à compléter sous 15 jours (spec 053) : le temps qui reste, puis le compte restreint.
export function BandeauFiche({
  espace,
  maintenant = new Date(),
}: {
  espace: Pick<EspaceEleve, "fiche_complete" | "fiche_avant_le" | "restreint">;
  maintenant?: Date;
}) {
  if (espace.fiche_complete) return null;
  const limite = espace.fiche_avant_le;
  const jours = limite
    ? Math.max(1, Math.ceil((new Date(limite).getTime() - maintenant.getTime()) / JOUR))
    : null;
  return (
    <div
      className={`mt-6 flex flex-col gap-4 rounded-3xl p-5 ring-1 sm:flex-row sm:items-center ${
        espace.restreint ? "bg-logo-red/10 ring-logo-red/40" : "bg-sun/25 ring-sun"
      }`}
    >
      {espace.restreint ? (
        <Lock aria-hidden className="size-7 shrink-0 text-logo-red" />
      ) : (
        <ClipboardList aria-hidden className="size-7 shrink-0 text-tangerine" />
      )}
      <p className="flex-1 font-semibold text-ink">
        {espace.restreint ? (
          <>
            Ton compte est restreint : tes points sont gelés, tu n'es plus au classement et tu n'as
            plus accès aux jeux ni à la certification. Complète ta fiche d'adhésion pour tout
            retrouver aussitôt.
          </>
        ) : (
          <>
            Complète ta fiche d'adhésion au Club Santé.
            {limite && jours !== null && (
              <>
                {" "}
                Il te reste{" "}
                <strong>
                  {jours} jour{jours > 1 ? "s" : ""}
                </strong>{" "}
                (jusqu'au {dateCourte(limite)}) : passé ce délai, ton compte sera restreint.
              </>
            )}
          </>
        )}
      </p>
      <Button asChild className="btn-fx rounded-full font-bold">
        <Link to="/ma-fiche">Compléter ma fiche</Link>
      </Button>
    </div>
  );
}
