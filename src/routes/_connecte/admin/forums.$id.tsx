import { createFileRoute, Link, notFound, redirect, useRouter } from "@tanstack/react-router";
import { ArrowLeft, Eye, Loader2, Lock } from "lucide-react";
import { useState } from "react";

import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { peut, peutVoirInscrits } from "@/lib/admin";
import {
  adminChangerForum,
  adminChargerForum,
  adminChargerMessagesForum,
  adminExclureDuForum,
  adminRetirerMessageForum,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  adminReadmettreDansForum,
  type EtatMessageLu,
  type PageMessagesAdmin,
} from "@/lib/api/client";
import { signer } from "@/lib/articles";
import { dateHeure } from "@/lib/dates";
import { ETATS_FORUM } from "@/lib/forums";

// Un forum pour l'équipe (spec 058). Les messages d'un privé ne se chargent qu'à la demande : c'est une lecture
// inscrite au journal.
export const Route = createFileRoute("/_connecte/admin/forums/$id")({
  beforeLoad: ({ context }) => {
    if (!peut(context.admin, "forums", "consulter")) throw redirect({ to: "/admin" });
  },
  gcTime: 0,
  loader: async ({ params }) => {
    try {
      return await adminChargerForum(params.id);
    } catch (e) {
      if (e instanceof ErreurApi && (e.statut === 404 || e.statut === 422)) throw notFound();
      throw e;
    }
  },
  head: () => ({
    meta: [{ title: "Forum — Administration" }, { name: "robots", content: "noindex" }],
  }),
  errorComponent: ServiceIndisponible,
  notFoundComponent: () => (
    <div className="space-y-3">
      <h1 className="text-3xl text-logo-blue">Forum introuvable</h1>
      <Link to="/admin/forums" className="font-bold text-logo-blue hover:underline">
        Retour aux forums
      </Link>
    </div>
  ),
  component: ForumAdmin,
});

type Geste =
  | { quoi: "clore" | "retirer" }
  | { quoi: "message" | "exclure"; messageId: string; etat: EtatMessageLu };

function ForumAdmin() {
  const forum = Route.useLoaderData();
  const { admin } = Route.useRouteContext();
  const router = useRouter();
  const [messages, setMessages] = useState<PageMessagesAdmin | null>(null);
  const [geste, setGeste] = useState<Geste | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const decideur = peut(admin, "forums", "modifier");
  const prive = forum.visibilite === "prive";
  const bouton = "h-11 rounded-full px-5 font-bold";

  async function essayer(action: () => Promise<unknown>) {
    setErreur(null);
    setEnCours(true);
    try {
      await action();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  }
  const lire = (page: number) =>
    essayer(async () => setMessages(await adminChargerMessagesForum(forum.id, page)));

  return (
    <div className="space-y-6">
      <Link
        to="/admin/forums"
        className="inline-flex items-center gap-2 text-sm font-bold text-logo-blue hover:underline"
      >
        <ArrowLeft className="size-4" /> Forums
      </Link>
      <header>
        <p className="flex flex-wrap items-center gap-2 text-xs font-extrabold uppercase">
          <span
            className={`inline-flex items-center gap-1 rounded-full px-3 py-1 ${prive ? "bg-sun/30" : "bg-mist text-logo-blue"}`}
          >
            {prive && <Lock aria-hidden className="size-3" />}
            {prive ? "Privé" : "Public"}
          </span>
          <span className="rounded-full bg-muted px-3 py-1">
            {forum.en_ligne || forum.etat === "retire" ? ETATS_FORUM[forum.etat] : "Hors ligne"}
          </span>
        </p>
        <h1 className="mt-2 break-words text-3xl text-logo-blue md:text-4xl">{forum.titre}</h1>
        <p className="mt-1 text-sm font-semibold text-muted-foreground">
          {forum.club}
          {forum.anime_par && ` · créé par ${signer(forum.anime_par)}`} · {forum.messages} message
          {forum.messages > 1 ? "s" : ""} · {forum.participants} participant
          {forum.participants > 1 ? "s" : ""}
        </p>
        <p className="mt-4 whitespace-pre-line break-words rounded-2xl bg-white p-5 shadow-card">
          {forum.presentation}
        </p>
        {forum.motif && (
          <p className="mt-3 rounded-2xl bg-sun/30 px-4 py-3 font-semibold">
            Motif de l'équipe : {forum.motif}
          </p>
        )}
      </header>

      {erreur && (
        <Alert variant="destructive">
          <AlertDescription>{erreur}</AlertDescription>
        </Alert>
      )}

      <div className="flex flex-wrap gap-2">
        {decideur &&
          forum.en_ligne &&
          (forum.etat === "ouvert" || (forum.etat === "clos" && !forum.motif)) && (
            <Button
              variant="outline"
              className={bouton}
              onClick={() => setGeste({ quoi: "clore" })}
            >
              {forum.etat === "ouvert" ? "Clore le forum" : "Empêcher sa réouverture"}
            </Button>
          )}
        {decideur && forum.etat !== "ouvert" && (
          <Button
            variant="outline"
            className={bouton}
            disabled={enCours}
            onClick={() =>
              void essayer(async () => {
                await adminChangerForum(forum.id, "rouvrir");
                await router.invalidate();
              })
            }
          >
            Rouvrir le forum
          </Button>
        )}
        {decideur && prive && forum.etat !== "retire" && (
          <Button
            variant="outline"
            className={`${bouton} text-logo-red`}
            onClick={() => setGeste({ quoi: "retirer" })}
          >
            Retirer le forum
          </Button>
        )}
        {!prive && forum.contenu_id && peut(admin, "moderation", "consulter") && (
          <Link
            to="/admin/moderation"
            search={{ type: "forum", etat: forum.en_ligne ? "publie" : "en_attente" }}
            className="inline-flex h-11 items-center rounded-full bg-white px-5 text-sm font-bold text-logo-blue ring-1 ring-border"
          >
            Ouvrir dans la file de modération
          </Link>
        )}
      </div>

      {forum.exclusions.length > 0 && (
        <section>
          <h2 className="text-2xl text-logo-blue">Élèves exclus</h2>
          <ul className="mt-3 divide-y rounded-2xl bg-white px-5 shadow-card">
            {forum.exclusions.map((x) => (
              <li key={x.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <span className="min-w-0 break-words">
                  <strong>{x.pseudonyme}</strong> ·{" "}
                  {x.par_equipe ? "par l'équipe" : "par un encadreur"}
                  <span className="block text-sm text-muted-foreground">{x.motif}</span>
                </span>
                {decideur && (
                  <Button
                    variant="outline"
                    className={bouton}
                    disabled={enCours}
                    onClick={() =>
                      void essayer(async () => {
                        await adminReadmettreDansForum(forum.id, x.id);
                        await router.invalidate();
                      })
                    }
                  >
                    Réadmettre
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2 className="text-2xl text-logo-blue">Messages</h2>
        {!messages ? (
          <div className="mt-3 space-y-3">
            {prive && (
              <p className="font-medium text-muted-foreground">
                Ce forum est réservé à son club. Ne le lis que pour une raison de protection ou de
                modération : ta lecture est inscrite au journal.
              </p>
            )}
            <Button className={bouton} disabled={enCours} onClick={() => void lire(1)}>
              {enCours ? <Loader2 className="size-4 animate-spin" /> : <Eye className="size-4" />}
              Lire les messages
            </Button>
          </div>
        ) : messages.total === 0 ? (
          <p className="mt-3 font-medium text-muted-foreground">Aucun message.</p>
        ) : (
          <>
            <ol className="mt-4 space-y-3">
              {messages.messages.map((x) => (
                <li key={x.id} className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-border">
                  <p className="flex flex-wrap items-center gap-2 text-sm">
                    <strong>{x.auteur}</strong>
                    {x.role && (
                      <span className="text-muted-foreground">
                        {x.role === "eleve" ? "élève" : "encadreur"}
                      </span>
                    )}
                    <span className="text-muted-foreground">· {dateHeure(x.cree_le)}</span>
                    {x.etat !== "visible" && (
                      <span className="rounded-full bg-logo-red/10 px-2 py-0.5 text-xs font-extrabold uppercase text-logo-red">
                        {x.etat === "masque" ? "Masqué, signalé" : "Retiré"}
                      </span>
                    )}
                    {x.signalements > 0 && (
                      <span className="rounded-full bg-sun/30 px-2 py-0.5 text-xs font-extrabold uppercase">
                        {x.signalements} signalement{x.signalements > 1 ? "s" : ""}
                      </span>
                    )}
                    {x.utilisateur_id && peutVoirInscrits(admin) && (
                      <Link
                        to="/admin/inscrits/$id"
                        params={{ id: x.utilisateur_id }}
                        className="font-bold text-logo-blue underline-offset-4 hover:underline"
                      >
                        Fiche de l'auteur
                      </Link>
                    )}
                  </p>
                  <p className="mt-2 whitespace-pre-line break-words">{x.texte}</p>
                  {x.motif && <p className="mt-1 text-sm font-semibold">Motif : {x.motif}</p>}
                  {decideur && (
                    <div className="mt-2 flex flex-wrap gap-2">
                      {prive && x.etat !== "retire" && (
                        <Button
                          variant="outline"
                          size="sm"
                          className="rounded-full text-logo-red"
                          onClick={() =>
                            setGeste({
                              quoi: "message",
                              messageId: x.id,
                              etat: x.etat === "masque" ? "masque" : "visible",
                            })
                          }
                        >
                          Retirer le message
                        </Button>
                      )}
                      {x.role === "eleve" && (
                        <Button
                          variant="outline"
                          size="sm"
                          className="rounded-full text-logo-red"
                          onClick={() =>
                            setGeste({ quoi: "exclure", messageId: x.id, etat: "visible" })
                          }
                        >
                          Exclure du forum
                        </Button>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ol>
            {messages.pages > 1 && (
              <nav aria-label="Pages des messages" className="mt-4 flex items-center gap-3 text-sm">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={messages.page <= 1 || enCours}
                  onClick={() => void lire(messages.page - 1)}
                >
                  Précédents
                </Button>
                <span>
                  Page {messages.page} sur {messages.pages}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={messages.page >= messages.pages || enCours}
                  onClick={() => void lire(messages.page + 1)}
                >
                  Suivants
                </Button>
              </nav>
            )}
          </>
        )}
      </section>

      <DialogueMotif
        ouvert={geste !== null}
        onOuvert={(o) => !o && setGeste(null)}
        titre={
          geste?.quoi === "clore"
            ? "Clore ce forum"
            : geste?.quoi === "retirer"
              ? "Retirer ce forum"
              : geste?.quoi === "exclure"
                ? "Exclure cet élève du forum"
                : "Retirer ce message"
        }
        description={
          geste?.quoi === "clore"
            ? "Le forum se lit encore, sans nouveau message. Toi ou un collègue pourrez le rouvrir, pas un encadreur."
            : geste?.quoi === "retirer"
              ? "Le club ne verra plus ce forum. L'équipe pourra encore le lire et le rouvrir."
              : geste?.quoi === "exclure"
                ? "L'élève lira encore ce forum, sans pouvoir y écrire. Un encadreur ne peut pas revenir sur ta décision."
                : "Plus personne ne le lira dans le club. Son auteur reçoit ton motif."
        }
        bouton="Confirmer"
        danger
        onConfirme={async (motif) => {
          if (!geste) return;
          if (!("messageId" in geste)) {
            await adminChangerForum(forum.id, geste.quoi, motif);
            await router.invalidate();
          } else {
            if (geste.quoi === "exclure")
              await adminExclureDuForum(forum.id, geste.messageId, motif);
            else await adminRetirerMessageForum(geste.messageId, motif, geste.etat);
            await Promise.all([lire(messages?.page ?? 1), router.invalidate()]);
          }
        }}
      />
    </div>
  );
}
