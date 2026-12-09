import { useId } from "react";

import { m } from "@/paraglide/messages.js";

export type EtatFiltre = "tous" | "actif" | "en_constitution";

// La pastille reprend la couleur du statut affiché dans la liste : vert pour un club actif, soleil en constitution.
const choix = (): { v: EtatFiltre; t: string; pastille: string }[] => [
  { v: "tous", t: m.carte_clubs_etat_tous(), pastille: "bg-muted-foreground/50" },
  { v: "actif", t: m.carte_clubs_etat_actif(), pastille: "bg-primary" },
  { v: "en_constitution", t: m.carte_clubs_etat_constitution(), pastille: "bg-sun" },
];

// Spec 073 : le choix de l'état du club, en barre de boutons bien visible plutôt qu'en liste déroulante discrète.
// Chaque bouton dit combien d'établissements il montre ; dans une colonne étroite, les boutons passent à la ligne.
export function FiltreEtatClub({
  etat,
  compteurs,
  onChange,
}: {
  etat: EtatFiltre;
  compteurs: Record<EtatFiltre, number>;
  onChange: (etat: EtatFiltre) => void;
}) {
  const libelle = useId();
  return (
    <div className="flex flex-col items-start gap-2">
      <span
        id={libelle}
        className="text-xs font-extrabold uppercase tracking-wider text-muted-foreground"
      >
        {m.carte_clubs_etat_club()}
      </span>
      <div
        role="group"
        aria-labelledby={libelle}
        className="inline-flex flex-wrap gap-1 rounded-3xl bg-white p-1 shadow-card ring-1 ring-border"
      >
        {choix().map((o) => {
          const on = etat === o.v;
          return (
            <button
              key={o.v}
              type="button"
              aria-pressed={on}
              onClick={() => onChange(o.v)}
              className={`inline-flex h-10 items-center gap-2 whitespace-nowrap rounded-full px-4 text-sm font-bold transition ${
                on ? "bg-logo-blue text-white shadow-sm" : "text-ink hover:bg-mist"
              }`}
            >
              <span
                aria-hidden
                className={`size-2.5 shrink-0 rounded-full ${o.pastille} ${on ? "ring-2 ring-white" : ""}`}
              />
              {o.t}
              <span
                className={`rounded-full px-2 py-0.5 text-xs font-extrabold tabular-nums ${
                  on ? "bg-white/20 text-white" : "bg-mist text-muted-foreground"
                }`}
              >
                {compteurs[o.v]}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
