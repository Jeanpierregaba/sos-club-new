import { Lock, MessageCircle, MessagesSquare, Users } from "lucide-react";
import type { ReactNode } from "react";

import type { ForumResume } from "@/lib/api/client";
import { signer } from "@/lib/articles";
import { dateCourte } from "@/lib/dates";
import { nombreMessages, nombreParticipants } from "@/lib/forums";
import { m } from "@/paraglide/messages.js";

// Le contenu d'une carte de forum : la page qui l'affiche l'entoure de son lien.
export function CarteForum({
  forum,
  axe,
  children,
}: {
  forum: ForumResume;
  axe: string;
  children?: ReactNode;
}) {
  return (
    <span className="block rounded-[1.5rem] bg-white p-5 shadow-card ring-1 ring-border transition group-hover:ring-logo-blue">
      <span className="flex flex-wrap items-center gap-2 text-xs font-extrabold uppercase">
        <span className="rounded-full bg-mist px-2.5 py-0.5 text-logo-blue">{axe}</span>
        {forum.visibilite === "prive" && (
          <span className="inline-flex items-center gap-1 rounded-full bg-sun/30 px-2.5 py-0.5 text-ink">
            <Lock aria-hidden className="size-3" /> {m.forums_prive()}
          </span>
        )}
        {forum.etat === "clos" && (
          <span className="rounded-full bg-muted px-2.5 py-0.5 text-ink/70">{m.forums_clos()}</span>
        )}
        {children}
      </span>
      <span className="mt-2 block break-words text-lg font-extrabold text-ink">{forum.titre}</span>
      <span className="mt-1 block text-sm font-semibold text-muted-foreground">
        {forum.club}
        {forum.anime_par && ` · ${m.forums_anime_par({ nom: signer(forum.anime_par) })}`}
      </span>
      <span className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm font-bold text-logo-blue">
        <span className="inline-flex items-center gap-1.5">
          <MessageCircle aria-hidden className="size-4" /> {nombreMessages(forum.messages)}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <Users aria-hidden className="size-4" /> {nombreParticipants(forum.participants)}
        </span>
        {forum.dernier_message_le && (
          <span className="inline-flex items-center gap-1.5 text-muted-foreground">
            <MessagesSquare aria-hidden className="size-4" />
            {m.forums_dernier_message({ date: dateCourte(forum.dernier_message_le) })}
          </span>
        )}
      </span>
    </span>
  );
}
