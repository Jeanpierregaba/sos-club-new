import { ChevronLeft, ChevronRight } from "lucide-react";

// Le passage d'une page à l'autre d'une liste ; rien à montrer quand tout tient sur une page.
export function Pages({
  page,
  total,
  parPage,
  onPage,
}: {
  page: number;
  total: number;
  parPage: number;
  onPage: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / parPage));
  if (pages <= 1) return null;
  const bouton =
    "inline-flex size-9 items-center justify-center rounded-full border bg-white disabled:opacity-40";
  return (
    <div className="flex items-center justify-end gap-2 text-sm font-semibold">
      <button
        type="button"
        disabled={page <= 1}
        onClick={() => onPage(page - 1)}
        aria-label="Page précédente"
        className={bouton}
      >
        <ChevronLeft className="size-4" />
      </button>
      <span>
        {page} / {pages}
      </span>
      <button
        type="button"
        disabled={page >= pages}
        onClick={() => onPage(page + 1)}
        aria-label="Page suivante"
        className={bouton}
      >
        <ChevronRight className="size-4" />
      </button>
    </div>
  );
}
