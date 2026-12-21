import { CHAMP } from "./champ";

// Deux dates, du… au… : l'une borne le choix de l'autre.
export function Periode({
  du,
  au,
  onDu,
  onAu,
}: {
  du: string | undefined;
  au: string | undefined;
  onDu: (jour: string | undefined) => void;
  onAu: (jour: string | undefined) => void;
}) {
  return (
    <div className="grid grid-cols-2 gap-2 sm:col-span-2">
      <label className="flex min-w-0 flex-col gap-1 text-xs font-bold text-muted-foreground">
        Du
        <input
          type="date"
          value={du ?? ""}
          max={au}
          onChange={(e) => onDu(e.target.value || undefined)}
          className={CHAMP}
        />
      </label>
      <label className="flex min-w-0 flex-col gap-1 text-xs font-bold text-muted-foreground">
        Au
        <input
          type="date"
          value={au ?? ""}
          min={du}
          onChange={(e) => onAu(e.target.value || undefined)}
          className={CHAMP}
        />
      </label>
    </div>
  );
}
