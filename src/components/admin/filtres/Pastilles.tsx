import { X } from "lucide-react";

export type Pastille<C> = [cle: string, texte: string | null | false | undefined, retrait: C];

// Les filtres actifs, chacun avec sa croix, et « Tout effacer ».
export function Pastilles<C extends object>({
  pastilles,
  onChange,
}: {
  pastilles: Pastille<C>[];
  onChange: (changement: C) => void;
}) {
  const actives = pastilles.filter(([, texte]) => texte);
  if (!actives.length) return null;
  const tout = Object.assign({}, ...actives.map(([, , retrait]) => retrait)) as C;

  return (
    <ul className="flex flex-wrap items-center gap-2" aria-label="Filtres actifs">
      {actives.map(([cle, texte, retrait]) => (
        <li
          key={cle}
          className="inline-flex max-w-full items-center gap-1 rounded-full bg-logo-blue/10 py-1 pl-3 pr-1 text-xs font-bold text-night"
        >
          <span className="truncate">{texte}</span>
          <button
            type="button"
            onClick={() => onChange(retrait)}
            aria-label={`Retirer le filtre ${texte}`}
            className="inline-flex size-6 shrink-0 items-center justify-center rounded-full hover:bg-white"
          >
            <X aria-hidden className="size-3.5" />
          </button>
        </li>
      ))}
      <li>
        <button
          type="button"
          onClick={() => onChange(tout)}
          className="rounded-full px-3 py-1 text-xs font-bold text-logo-blue hover:underline"
        >
          Tout effacer
        </button>
      </li>
    </ul>
  );
}
