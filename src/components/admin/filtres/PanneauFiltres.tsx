import { SlidersHorizontal } from "lucide-react";
import { type ReactNode, useId, useState } from "react";

// La recherche, toujours visible, et les autres filtres. Sur un téléphone, ils se replient sous un bouton : la liste
// reste à portée de pouce.
export function PanneauFiltres({
  recherche,
  nbFiltres,
  children,
}: {
  recherche: ReactNode;
  nbFiltres: number;
  children: ReactNode;
}) {
  const [deplies, setDeplies] = useState(false);
  const id = useId();
  return (
    <>
      <div className="flex gap-2">
        <div className="min-w-0 flex-1">{recherche}</div>
        <button
          type="button"
          onClick={() => setDeplies((d) => !d)}
          aria-expanded={deplies}
          aria-controls={id}
          className="inline-flex h-11 shrink-0 items-center gap-1.5 rounded-full border bg-white px-4 text-sm font-bold sm:hidden"
        >
          <SlidersHorizontal aria-hidden className="size-4" /> Filtres
          {nbFiltres > 0 && ` (${nbFiltres})`}
        </button>
      </div>
      <div
        id={id}
        className={`${deplies ? "grid" : "hidden"} gap-2 sm:grid sm:grid-cols-2 lg:grid-cols-4`}
      >
        {children}
      </div>
    </>
  );
}
