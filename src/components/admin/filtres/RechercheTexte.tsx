import { Search } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

import { CHAMP } from "./champ";

// La recherche part 300 ms après la dernière frappe, ou tout de suite par Entrée. Une seule lettre n'est pas envoyée.
export function RechercheTexte({
  valeur,
  libelle,
  placeholder,
  compact = false,
  onChange,
}: {
  valeur: string;
  libelle: string;
  placeholder: string;
  // Un champ parmi les autres filtres (étiquette au-dessus), plutôt que la recherche principale (loupe).
  compact?: boolean;
  onChange: (q?: string) => void;
}) {
  const id = useId();
  const [texte, setTexte] = useState(valeur);
  const envoye = useRef(valeur);
  useEffect(() => {
    // Un filtre effacé ailleurs (pastille, « Tout effacer ») vide aussi le champ.
    if (valeur !== envoye.current) {
      envoye.current = valeur;
      setTexte(valeur);
    }
  }, [valeur]);

  const envoyer = (brut: string) => {
    const propre = brut.trim();
    const q = propre.length >= 2 ? propre : undefined;
    if ((q ?? "") === envoye.current) return;
    envoye.current = q ?? "";
    onChange(q);
  };
  useEffect(() => {
    const minuteur = setTimeout(() => envoyer(texte), 300);
    return () => clearTimeout(minuteur);
    // `envoyer` ne dépend que du texte et de la dernière valeur envoyée.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [texte]);

  const champ = (
    <input
      id={id}
      type="search"
      value={texte}
      maxLength={100}
      onChange={(e) => setTexte(e.target.value)}
      onKeyDown={(e) => e.key === "Enter" && envoyer(texte)}
      aria-label={compact ? undefined : libelle}
      placeholder={placeholder}
      className={compact ? CHAMP : `${CHAMP} h-11 w-full pl-10`}
    />
  );
  if (compact)
    return (
      <div className="flex min-w-0 flex-col gap-1">
        <label htmlFor={id} className="text-xs font-bold text-muted-foreground">
          {libelle}
        </label>
        {champ}
      </div>
    );
  return (
    <div className="relative">
      <Search
        aria-hidden
        className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
      />
      {champ}
    </div>
  );
}
