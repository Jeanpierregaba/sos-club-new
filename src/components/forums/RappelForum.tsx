import { ShieldCheck } from "lucide-react";

import { m } from "@/paraglide/messages.js";

// Le rappel en tête de chaque forum (spec 058) : il protège des mineurs, il ne se replie pas.
export function RappelForum({ prive = false }: { prive?: boolean }) {
  return (
    <aside
      aria-label={m.forums_rappel_titre()}
      className="rounded-[1.5rem] bg-sun/20 p-5 text-sm font-medium ring-1 ring-sun"
    >
      <p className="flex items-center gap-2 font-extrabold text-ink">
        <ShieldCheck aria-hidden className="size-5 shrink-0" /> {m.forums_rappel_titre()}
      </p>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-ink/85">
        <li>{m.forums_rappel_noms()}</li>
        <li>{m.forums_rappel_diagnostic()}</li>
        <li>{m.forums_rappel_urgence()}</li>
        <li>{prive ? m.forums_rappel_prive() : m.forums_rappel_public()}</li>
      </ul>
    </aside>
  );
}
