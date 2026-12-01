import { Lock } from "lucide-react";

import type { ForumDetail } from "@/lib/api/client";
import { signer } from "@/lib/articles";
import { nombreMessages, nombreParticipants } from "@/lib/forums";
import { m } from "@/paraglide/messages.js";

// Le sujet d'un forum, en tête de sa page publique ou privée.
export function EnTeteForum({ forum, axe }: { forum: ForumDetail; axe: string }) {
  return (
    <header className="rounded-[2rem] bg-white p-6 shadow-card ring-1 ring-border md:p-10">
      <div className="flex flex-wrap items-center gap-2 text-xs font-extrabold uppercase">
        <span className="rounded-full bg-mist px-3 py-1 text-logo-blue">{axe}</span>
        {forum.visibilite === "prive" && (
          <span className="inline-flex items-center gap-1 rounded-full bg-sun/30 px-3 py-1 text-ink">
            <Lock aria-hidden className="size-3" /> {m.forums_prive()}
          </span>
        )}
        {forum.etat === "clos" && (
          <span className="rounded-full bg-muted px-3 py-1 text-ink/70">{m.forums_clos()}</span>
        )}
      </div>
      <h1 className="mt-4 break-words text-4xl leading-tight text-logo-blue md:text-5xl">
        {forum.titre}
      </h1>
      <p className="mt-3 text-sm font-semibold text-muted-foreground">
        {forum.club}
        {forum.anime_par && ` · ${m.forums_anime_par({ nom: signer(forum.anime_par) })}`}
        {` · ${nombreMessages(forum.messages)} · ${nombreParticipants(forum.participants)}`}
      </p>
      <p className="mt-5 whitespace-pre-line break-words font-medium text-ink/90">
        {forum.presentation}
      </p>
      {forum.etat === "clos" && (
        <p className="mt-5 rounded-2xl bg-muted px-4 py-3 text-sm font-semibold">
          {m.forums_clos_texte()}
        </p>
      )}
    </header>
  );
}
