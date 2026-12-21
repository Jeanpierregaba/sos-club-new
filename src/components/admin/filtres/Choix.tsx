import { useId } from "react";

import { CHAMP } from "./champ";

export function Choix({
  libelle,
  valeur,
  options,
  tous,
  onChange,
}: {
  libelle: string;
  valeur: string | undefined;
  options: readonly (readonly [string, string])[];
  tous: string;
  onChange: (valeur: string | undefined) => void;
}) {
  const id = useId();
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-xs font-bold text-muted-foreground">
        {libelle}
      </label>
      <select
        id={id}
        value={valeur ?? ""}
        onChange={(e) => onChange(e.target.value || undefined)}
        className={CHAMP}
      >
        <option value="">{tous}</option>
        {options.map(([cle, texte]) => (
          <option key={cle} value={cle}>
            {texte}
          </option>
        ))}
      </select>
    </div>
  );
}
