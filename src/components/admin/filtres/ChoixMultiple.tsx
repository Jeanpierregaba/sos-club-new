import { Check, ChevronDown } from "lucide-react";
import { useId } from "react";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

import { CHAMP } from "./champ";

// Plusieurs valeurs d'un même filtre, cochées dans une liste ; aucune cochée vaut « toutes ».
export function ChoixMultiple<T extends string>({
  libelle,
  valeurs,
  options,
  tous,
  onChange,
}: {
  libelle: string;
  valeurs: readonly T[] | undefined;
  options: readonly (readonly [T, string])[];
  tous: string;
  onChange: (valeurs: T[] | undefined) => void;
}) {
  const id = useId();
  const cochees = new Set(valeurs ?? []);
  const resume =
    cochees.size === 0
      ? tous
      : cochees.size === 1
        ? (options.find(([cle]) => cochees.has(cle))?.[1] ?? tous)
        : `${cochees.size} choisis`;
  const basculer = (cle: T) => {
    const suivantes = options
      .map(([c]) => c)
      .filter((c) => (c === cle ? !cochees.has(c) : cochees.has(c)));
    onChange(suivantes.length ? suivantes : undefined);
  };

  return (
    <div className="flex min-w-0 flex-col gap-1">
      <span id={id} className="text-xs font-bold text-muted-foreground">
        {libelle}
      </span>
      <Popover>
        <PopoverTrigger
          aria-labelledby={id}
          aria-describedby={`${id}-resume`}
          className={`${CHAMP} flex items-center justify-between gap-2 text-left`}
        >
          <span id={`${id}-resume`} className="truncate">
            {resume}
          </span>
          <ChevronDown aria-hidden className="size-4 shrink-0 text-muted-foreground" />
        </PopoverTrigger>
        <PopoverContent align="start" className="max-h-80 w-72 overflow-y-auto rounded-2xl p-1.5">
          <ul aria-labelledby={id} className="space-y-0.5">
            {options.map(([cle, texte]) => {
              const coche = cochees.has(cle);
              return (
                <li key={cle}>
                  <button
                    type="button"
                    role="checkbox"
                    aria-checked={coche}
                    onClick={() => basculer(cle)}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-sm font-semibold hover:bg-muted"
                  >
                    <span
                      aria-hidden
                      className={`flex size-4 shrink-0 items-center justify-center rounded border ${
                        coche ? "border-logo-blue bg-logo-blue text-white" : "bg-white"
                      }`}
                    >
                      {coche && <Check className="size-3" />}
                    </span>
                    {texte}
                  </button>
                </li>
              );
            })}
          </ul>
          {cochees.size > 0 && (
            <button
              type="button"
              onClick={() => onChange(undefined)}
              className="mt-1 w-full rounded-xl px-3 py-2 text-left text-xs font-bold text-logo-blue hover:underline"
            >
              {tous}
            </button>
          )}
        </PopoverContent>
      </Popover>
    </div>
  );
}
