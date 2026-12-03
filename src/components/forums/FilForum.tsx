import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { EyeOff, Flag, Loader2, Reply, Send, Trash2, UserX, X } from "lucide-react";
import { useRef, useState } from "react";

import { DialogueDecision } from "@/components/forums/DialogueDecision";
import { DialogueTexte } from "@/components/forums/DialogueTexte";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useMoi } from "@/hooks/use-moi";
import {
  chargerMesMessagesForum,
  chargerMessagesForum,
  ecrireDansForum,
  ErreurApi,
  exclureDuForum,
  MESSAGE_INDISPONIBLE,
  retirerMessage,
  retirerMonMessage,
  signalerMessage,
  type ForumDetail,
  type MessageForum,
} from "@/lib/api/client";
import { signer } from "@/lib/articles";
import { dateHeure } from "@/lib/dates";
import { LIMITES_FORUM } from "@/lib/forums";
import { m } from "@/paraglide/messages.js";

type Geste = { quoi: "signaler" | "retirer" | "exclure"; message: MessageForum };

const extrait = (texte: string) => (texte.length > 90 ? `${texte.slice(0, 89).trimEnd()}…` : texte);
const enClair = (e: unknown) => (e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);

// Le fil d'un forum, public ou privé (spec 058). Le texte d'un message s'affiche tel quel, jamais interprété : ni HTML,
// ni Markdown, ni lien.
export function FilForum({
  forum,
  onChange,
}: {
  forum: ForumDetail;
  onChange?: () => Promise<unknown>;
}) {
  const { visibilite, id } = forum;
  const prive = visibilite === "prive";
  const client = useQueryClient();
  const { data: moi } = useMoi();
  const [page, setPage] = useState(1);
  const [reponse, setReponse] = useState<MessageForum | null>(null);
  const [geste, setGeste] = useState<Geste | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const champ = useRef<HTMLTextAreaElement>(null);

  const cle = ["forum", id];
  const fil = useQuery({
    queryKey: [...cle, "messages", page],
    queryFn: () => chargerMessagesForum(visibilite, id, page),
  });
  const miens = useQuery({
    queryKey: [...cle, "miens"],
    queryFn: () => chargerMesMessagesForum(id),
    enabled: !prive && (moi?.role === "eleve" || moi?.role === "encadreur"),
  });
  const rafraichir = async () => {
    await client.invalidateQueries({ queryKey: cle });
    await onChange?.();
  };
  const parId = new Map((fil.data?.messages ?? []).map((x) => [x.id, x]));
  const total = fil.data?.total ?? 0;

  const retirerLeMien = async (messageId: string) => {
    setErreur(null);
    if (!window.confirm("Retirer ton message ? Les autres ne le liront plus.")) return;
    try {
      await retirerMonMessage(visibilite, messageId);
    } catch (e) {
      setErreur(enClair(e));
    }
    await rafraichir();
  };

  return (
    <section aria-labelledby="fil" className="mt-10">
      <h2 id="fil" className="text-2xl text-logo-blue">
        {m.forums_messages()}{" "}
        {total > 0 && <span className="text-base text-muted-foreground">({total})</span>}
      </h2>

      {fil.isError ? (
        <p className="mt-4 text-sm text-muted-foreground">{m.forums_messages_indisponibles()}</p>
      ) : fil.isPending ? (
        <Loader2
          className="mt-4 size-5 animate-spin text-muted-foreground"
          aria-label={m.commun_chargement()}
        />
      ) : total === 0 ? (
        <p className="mt-4 font-medium text-muted-foreground">{m.forums_aucun_message()}</p>
      ) : (
        <ol className="mt-5 space-y-4">
          {fil.data.messages.map((message) => (
            <UnMessage
              key={message.id}
              message={message}
              origine={message.reponse_a ? (parId.get(message.reponse_a) ?? null) : undefined}
              prive={prive}
              droits={forum.droits}
              connecte={Boolean(moi)}
              onRepondre={() => {
                setReponse(message);
                champ.current?.focus();
              }}
              onGeste={(quoi) => {
                setInfo(null);
                setGeste({ quoi, message });
              }}
              onRetirerLeMien={() => void retirerLeMien(message.id)}
            />
          ))}
        </ol>
      )}

      {fil.data && fil.data.pages > 1 && (
        <nav
          aria-label={m.forums_pages()}
          className="mt-5 flex flex-wrap items-center gap-3 text-sm"
        >
          <Button
            variant="outline"
            size="sm"
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
          >
            {m.classement_precedents()}
          </Button>
          <span>{m.articles_page_sur({ page: String(page), pages: String(fil.data.pages) })}</span>
          <Button
            variant="outline"
            size="sm"
            disabled={page >= fil.data.pages}
            onClick={() => setPage(page + 1)}
          >
            {m.classement_suivants()}
          </Button>
          {page < fil.data.pages && (
            <Button variant="ghost" size="sm" onClick={() => setPage(fil.data.pages)}>
              {m.forums_derniers_messages()}
            </Button>
          )}
        </nav>
      )}

      {(miens.data ?? []).map((x) => (
        <div key={x.id} className="mt-4 rounded-2xl border border-dashed bg-sun/10 p-4">
          <p className="text-xs font-bold text-ink/70">
            {x.etat === "en_attente"
              ? "Ton message · en attente de validation"
              : x.etat === "refuse"
                ? "Ton message · refusé"
                : "Ton message · retiré du site"}
          </p>
          <p className="mt-2 whitespace-pre-line break-words text-ink/80">{x.texte}</p>
          {x.motif && <p className="mt-2 text-sm font-semibold">Motif : {x.motif}</p>}
          {x.etat === "en_attente" && (
            <Button
              variant="ghost"
              size="sm"
              className="mt-2"
              onClick={() => void retirerLeMien(x.id)}
            >
              <Trash2 className="size-4" /> Retirer
            </Button>
          )}
        </div>
      ))}

      {(info || erreur) && (
        <p
          role={erreur ? "alert" : "status"}
          className={`mt-4 rounded-2xl px-4 py-3 text-sm font-semibold ${erreur ? "bg-logo-red/10" : "bg-leaf/20"}`}
        >
          {erreur ?? info}
        </p>
      )}

      {!moi ? (
        !prive && (
          <p className="mt-6 rounded-2xl bg-mist p-4 text-sm">
            <Link to="/connexion" className="font-bold text-logo-blue hover:underline">
              {m.forums_connecte_toi()}
            </Link>
            {m.forums_pour_ecrire()}
          </p>
        )
      ) : forum.droits.ecrire ? (
        <Formulaire
          forum={forum}
          eleve={moi.role === "eleve"}
          reponse={reponse}
          champ={champ}
          onAnnuleReponse={() => setReponse(null)}
          onEnvoye={async () => {
            setReponse(null);
            setErreur(null);
            setInfo(
              prive ? null : "Merci ! Ton message paraîtra après sa validation par l'équipe.",
            );
            await rafraichir();
            if (prive) {
              // Le nouveau message est à la fin du fil, parfois sur une page de plus.
              const premiere = await chargerMessagesForum(visibilite, id, 1).catch(() => null);
              if (premiere) setPage(premiere.pages);
            }
          }}
        />
      ) : (
        moi.role !== "admin" && (
          <p className="mt-6 rounded-2xl bg-mist p-4 text-sm font-semibold">
            {forum.droits.raison}
          </p>
        )
      )}

      <DialogueTexte
        ouvert={geste?.quoi === "signaler"}
        onFerme={() => setGeste(null)}
        titre="Signaler ce message"
        description={
          prive
            ? "Le message est caché le temps qu'un encadrant ou l'équipe décide. Son auteur ne sait pas qui l'a signalé. N'écris aucun nom."
            : "L'équipe nationale reçoit ton signalement et décide. L'auteur du message ne sait pas qui l'a signalé. N'écris aucun nom."
        }
        libelle="Que se passe-t-il ?"
        bouton="Signaler"
        onConfirme={async (motif) => {
          await signalerMessage(visibilite, geste!.message.id, motif);
          setInfo("Merci, ton signalement est transmis.");
          await rafraichir();
        }}
      />
      <DialogueDecision
        ouvert={geste?.quoi === "retirer"}
        onFerme={() => setGeste(null)}
        titre="Retirer ce message"
        description="Plus personne ne le lira dans le club."
        bouton="Retirer le message"
        onConfirme={async (motif) => {
          // Un message affiché est visible : s'il vient d'être masqué ou décidé, l'API refuse.
          await retirerMessage(geste!.message.id, motif, "visible");
          await rafraichir();
        }}
      />
      <DialogueDecision
        ouvert={geste?.quoi === "exclure"}
        onFerme={() => setGeste(null)}
        titre="Exclure cet élève du forum"
        description="Il lira encore ce forum, sans pouvoir y écrire. Tu peux le réadmettre depuis « Mes forums »."
        bouton="Exclure"
        onConfirme={async (motif) => {
          await exclureDuForum(id, geste!.message.id, motif);
          setInfo("L'élève ne peut plus écrire dans ce forum.");
          await rafraichir();
        }}
      />
    </section>
  );
}

function UnMessage({
  message,
  origine,
  prive,
  droits,
  connecte,
  onRepondre,
  onGeste,
  onRetirerLeMien,
}: {
  message: MessageForum;
  // Le message auquel celui-ci répond : `undefined` s'il n'en est pas un, `null` s'il est sur une autre page.
  origine: MessageForum | null | undefined;
  prive: boolean;
  droits: ForumDetail["droits"];
  connecte: boolean;
  onRepondre: () => void;
  onGeste: (quoi: Geste["quoi"]) => void;
  onRetirerLeMien: () => void;
}) {
  if (message.texte === null)
    return (
      <li className="rounded-2xl border border-dashed p-4 text-sm font-medium text-muted-foreground">
        <p className="flex items-center gap-2">
          <EyeOff aria-hidden className="size-4" />
          {message.etat === "masque"
            ? "Message signalé, en cours d'examen"
            : message.retire_par_auteur
              ? "Message retiré par son auteur"
              : "Message retiré"}
        </p>
        {message.motif && <p className="mt-1 font-semibold text-ink">Motif : {message.motif}</p>}
      </li>
    );
  const auteurEleve = message.signature?.profil === "eleve";
  const petit = "h-9 rounded-full px-3 text-xs font-bold";
  return (
    <li
      className={`rounded-2xl p-4 shadow-sm ${message.animateur ? "bg-mist ring-1 ring-logo-blue/30" : "bg-white"} ${origine !== undefined ? "ml-4 sm:ml-10" : ""}`}
    >
      <p className="text-sm">
        <strong className="text-ink">{message.signature && signer(message.signature)}</strong>
        {message.animateur && (
          <span className="ml-2 rounded-full bg-logo-blue px-2 py-0.5 text-[11px] font-extrabold uppercase text-white">
            {m.forums_encadreur()}
          </span>
        )}
        {message.mien && (
          <span className="ml-2 text-xs font-bold text-primary">{m.forums_toi()}</span>
        )}
        <span className="text-muted-foreground"> · {dateHeure(message.cree_le)}</span>
      </p>
      {origine !== undefined && (
        <p className="mt-2 border-l-4 border-border pl-3 text-sm text-muted-foreground">
          {origine?.texte
            ? m.forums_en_reponse_a({
                nom: origine.signature?.nom ?? "",
                texte: extrait(origine.texte),
              })
            : m.forums_en_reponse()}
        </p>
      )}
      <p className="mt-2 whitespace-pre-line break-words text-ink/90">{message.texte}</p>
      {connecte && (
        <div className="-ml-2 mt-2 flex flex-wrap gap-1">
          {droits.ecrire && (
            <Button variant="ghost" className={petit} onClick={onRepondre}>
              <Reply className="size-4" /> Répondre
            </Button>
          )}
          {message.mien ? (
            <Button variant="ghost" className={petit} onClick={onRetirerLeMien}>
              <Trash2 className="size-4" /> Retirer
            </Button>
          ) : message.signale ? (
            <span className="inline-flex h-9 items-center gap-1.5 px-3 text-xs font-bold text-muted-foreground">
              <Flag aria-hidden className="size-4" /> Signalé
            </span>
          ) : (
            droits.signaler && (
              <Button variant="ghost" className={petit} onClick={() => onGeste("signaler")}>
                <Flag className="size-4" /> Signaler
              </Button>
            )
          )}
          {droits.animer && auteurEleve && !message.mien && (
            <>
              {prive && (
                <Button
                  variant="ghost"
                  className={`${petit} text-logo-red`}
                  onClick={() => onGeste("retirer")}
                >
                  <Trash2 className="size-4" /> Retirer le message
                </Button>
              )}
              <Button
                variant="ghost"
                className={`${petit} text-logo-red`}
                onClick={() => onGeste("exclure")}
              >
                <UserX className="size-4" /> Exclure du forum
              </Button>
            </>
          )}
        </div>
      )}
    </li>
  );
}

function Formulaire({
  forum,
  eleve,
  reponse,
  champ,
  onAnnuleReponse,
  onEnvoye,
}: {
  forum: ForumDetail;
  eleve: boolean;
  reponse: MessageForum | null;
  champ: React.RefObject<HTMLTextAreaElement | null>;
  onAnnuleReponse: () => void;
  onEnvoye: () => Promise<unknown>;
}) {
  const [texte, setTexte] = useState("");
  const [afficherClub, setAfficherClub] = useState(true);
  const envoi = useMutation({
    mutationFn: () =>
      ecrireDansForum(forum.visibilite, forum.id, {
        texte,
        reponse_a: reponse?.id ?? null,
        afficher_club: afficherClub,
      }),
    // Un envoi qui échoue garde le texte saisi.
    onSuccess: async () => {
      setTexte("");
      await onEnvoye();
    },
  });
  const vide = texte.trim().length === 0;
  const prive = forum.visibilite === "prive";

  return (
    <form
      className="mt-6 space-y-3 rounded-2xl bg-white p-4 shadow-sm"
      onSubmit={(e) => {
        e.preventDefault();
        if (!vide && !envoi.isPending) envoi.mutate();
      }}
    >
      {reponse && (
        <p className="flex items-start justify-between gap-2 rounded-xl bg-mist px-3 py-2 text-sm">
          <span className="min-w-0 break-words">
            En réponse à <strong>{reponse.signature?.nom}</strong> : {extrait(reponse.texte ?? "")}
          </span>
          <button
            type="button"
            onClick={onAnnuleReponse}
            aria-label="Ne plus répondre à ce message"
            className="inline-flex size-9 shrink-0 items-center justify-center rounded-full hover:bg-white"
          >
            <X className="size-4" />
          </button>
        </p>
      )}
      <Label htmlFor="message-forum">Ton message</Label>
      <Textarea
        id="message-forum"
        ref={champ}
        value={texte}
        maxLength={LIMITES_FORUM.message}
        rows={4}
        readOnly={envoi.isPending}
        onChange={(e) => setTexte(e.target.value)}
        placeholder="Partage ton avis ou ton expérience, avec respect."
      />
      {eleve && !prive && (
        <label className="flex items-center gap-3 text-sm">
          <Checkbox checked={afficherClub} onCheckedChange={(v) => setAfficherClub(v === true)} />
          Afficher mon club à côté de mon pseudonyme
        </label>
      )}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-xs text-muted-foreground">
          {texte.length} / {LIMITES_FORUM.message} ·{" "}
          {prive ? "visible aussitôt par ton club" : "visible après validation par l'équipe"}
        </span>
        <Button type="submit" className="rounded-full font-bold" disabled={vide || envoi.isPending}>
          {envoi.isPending ? (
            <Loader2 className="size-4 animate-spin" />
          ) : (
            <Send className="size-4" />
          )}
          Envoyer
        </Button>
      </div>
      {envoi.error && (
        <Alert variant="destructive">
          <AlertDescription>{enClair(envoi.error)}</AlertDescription>
        </Alert>
      )}
    </form>
  );
}
