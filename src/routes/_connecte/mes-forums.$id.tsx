import {
  createFileRoute,
  Link,
  notFound,
  redirect,
  useNavigate,
  useRouter,
} from "@tanstack/react-router";
import { ArrowLeft, MessagesSquare } from "lucide-react";
import { useState } from "react";

import { EtatContenu } from "@/components/articles/EtatContenu";
import { DialogueDecision } from "@/components/forums/DialogueDecision";
import { FormulaireForum } from "@/components/forums/FormulaireForum";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Button } from "@/components/ui/button";
import {
  chargerAnimation,
  chargerAxes,
  chargerForumAnime,
  cloreForum,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  modifierForum,
  readmettreDansForum,
  reprendreForum,
  retablirMessage,
  retirerMessage,
  rouvrirForum,
  soumettreForum,
  supprimerForum,
  type AnimationForum,
} from "@/lib/api/client";
import { signer } from "@/lib/articles";
import { dateHeure } from "@/lib/dates";
import { ETATS_FORUM, nombreMessages, nombreParticipants, VISIBILITES } from "@/lib/forums";

// Gérer un forum de mon club (spec 058) : son sujet, son état, ses signalements et ses exclusions.
export const Route = createFileRoute("/_connecte/mes-forums/$id")({
  gcTime: 0,
  beforeLoad: ({ context }) => {
    if (context.moi.role !== "encadreur") throw redirect({ to: "/mon-espace" });
  },
  loader: async ({ params }) => {
    try {
      const forum = await chargerForumAnime(params.id);
      const [axes, animation] = await Promise.all([
        chargerAxes(),
        forum.en_ligne ? chargerAnimation(params.id) : Promise.resolve(null),
      ]);
      return { forum, axes, animation };
    } catch (e) {
      if (e instanceof ErreurApi && (e.statut === 404 || e.statut === 422)) throw notFound();
      throw e;
    }
  },
  head: () => ({
    meta: [
      { title: "Animer un forum — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  notFoundComponent: () => (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-3xl">
        <h1 className="text-4xl text-logo-blue">Forum introuvable</h1>
        <p className="mt-3 font-medium text-muted-foreground">
          Il n'existe pas, ou l'équipe l'a retiré.
        </p>
        <Link
          to="/mes-forums"
          className="mt-6 inline-flex font-bold text-logo-blue hover:underline"
        >
          Retour à mes forums
        </Link>
      </div>
    </main>
  ),
  component: AnimerForum,
});

function AnimerForum() {
  const { forum, axes, animation } = Route.useLoaderData();
  const router = useRouter();
  const naviguer = useNavigate();
  const [modification, setModification] = useState(false);
  const [retrait, setRetrait] = useState<AnimationForum["signalements"][number] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const prive = forum.visibilite === "prive";
  const recharger = () => router.invalidate();

  async function agir(action: () => Promise<unknown>) {
    if (enCours) return;
    setErreur(null);
    setEnCours(true);
    try {
      await action();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      await recharger();
      setEnCours(false);
    }
  }

  const bouton = "h-11 rounded-full px-6 font-bold";
  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-3xl space-y-6">
        <Link
          to="/mes-forums"
          className="inline-flex items-center gap-2 text-sm font-bold text-logo-blue hover:underline"
        >
          <ArrowLeft className="size-4" /> Mes forums
        </Link>
        <header>
          <div className="flex flex-wrap items-center gap-2 text-xs font-extrabold uppercase">
            <span className="rounded-full bg-mist px-3 py-1 text-logo-blue">
              {VISIBILITES[forum.visibilite]}
            </span>
            {forum.etat_contenu && (
              <EtatContenu etat={forum.etat_contenu} enLigne={forum.en_ligne} />
            )}
            {forum.en_ligne && (
              <span className="rounded-full bg-white px-3 py-1 ring-1 ring-border">
                {ETATS_FORUM[forum.etat]}
              </span>
            )}
          </div>
          <h1 className="mt-3 break-words text-4xl leading-tight text-logo-blue md:text-5xl">
            {forum.titre}
          </h1>
          <p className="mt-2 text-sm font-semibold text-muted-foreground">
            {axes.find((a) => a.code === forum.axe_code)?.libelle ?? forum.axe_code}
            {forum.anime_par &&
              ` · créé par ${forum.mien && !prive ? "toi" : signer(forum.anime_par)}`}
            {forum.en_ligne &&
              ` · ${nombreMessages(forum.messages)} · ${nombreParticipants(forum.participants)}`}
          </p>
        </header>

        {forum.motif_decision && (
          <p className="rounded-2xl bg-sun/30 px-4 py-3 font-semibold">
            Message de l'équipe : {forum.motif_decision}
          </p>
        )}
        {erreur && (
          <p role="alert" className="rounded-2xl bg-logo-red/10 px-4 py-3 text-sm font-semibold">
            {erreur}
          </p>
        )}

        <div className="flex flex-wrap gap-3">
          {forum.en_ligne && (
            <Link
              to={prive ? "/mon-club/forums/$id" : "/forums/$id"}
              params={{ id: forum.id }}
              className="inline-flex h-11 items-center gap-2 rounded-full bg-logo-blue px-6 font-bold text-white"
            >
              <MessagesSquare className="size-4" /> Ouvrir la discussion
            </Link>
          )}
          {forum.soumettable && !modification && (
            <Button
              className={bouton}
              disabled={enCours}
              onClick={() => void agir(() => soumettreForum(forum.id, forum.version))}
            >
              Soumettre à l'équipe
            </Button>
          )}
          {forum.retirable && (
            <Button
              variant="outline"
              className={bouton}
              disabled={enCours}
              onClick={() => void agir(() => reprendreForum(forum.id, forum.version))}
            >
              Reprendre pour modifier
            </Button>
          )}
          {forum.modifiable && !modification && (
            <Button variant="outline" className={bouton} onClick={() => setModification(true)}>
              Modifier
            </Button>
          )}
          {forum.supprimable && (
            <Button
              variant="outline"
              className={`${bouton} text-logo-red`}
              disabled={enCours}
              onClick={() => {
                if (!window.confirm("Supprimer ce brouillon ? Il ne pourra pas être récupéré."))
                  return;
                setErreur(null);
                void supprimerForum(forum.id, forum.version)
                  .then(() => naviguer({ to: "/mes-forums" }))
                  .catch((e: unknown) =>
                    setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE),
                  );
              }}
            >
              Supprimer le brouillon
            </Button>
          )}
          {forum.en_ligne && forum.etat === "ouvert" && !modification && (
            <Button
              variant="outline"
              className={bouton}
              disabled={enCours}
              onClick={() => void agir(() => cloreForum(forum.id))}
            >
              Clore le forum
            </Button>
          )}
          {forum.en_ligne && forum.etat === "clos" && !modification && (
            <Button
              variant="outline"
              className={bouton}
              disabled={enCours}
              onClick={() => void agir(() => rouvrirForum(forum.id))}
            >
              Rouvrir le forum
            </Button>
          )}
        </div>

        {modification ? (
          <div className="space-y-3">
            <FormulaireForum
              initial={{
                titre: forum.titre,
                axe_code: forum.axe_code,
                presentation: forum.presentation,
              }}
              axes={axes}
              bouton="Enregistrer"
              onEnvoi={async (sujet) => {
                await modifierForum(forum.id, forum.version, sujet);
                setModification(false);
                await recharger();
              }}
            />
            {!prive && forum.en_ligne && (
              <p className="text-sm font-medium text-muted-foreground">
                La version en ligne reste affichée jusqu'à la validation de ta modification.
              </p>
            )}
            <Button variant="outline" className={bouton} onClick={() => setModification(false)}>
              Fermer sans enregistrer
            </Button>
          </div>
        ) : (
          <section className="rounded-[1.75rem] bg-white p-5 shadow-card md:p-7">
            <h2 className="text-xl text-logo-blue">Présentation</h2>
            <p className="mt-2 whitespace-pre-line break-words font-medium">{forum.presentation}</p>
          </section>
        )}

        {animation && (
          <>
            <section className="rounded-[1.75rem] bg-white p-5 shadow-card md:p-7">
              <h2 className="text-xl text-logo-blue">Messages signalés</h2>
              {!prive ? (
                <p className="mt-2 text-sm font-medium text-muted-foreground">
                  Dans un forum public, l'équipe nationale reçoit les signalements et décide.
                </p>
              ) : animation.signalements.length === 0 ? (
                <p className="mt-2 text-sm font-medium text-muted-foreground">
                  Aucun message à examiner.
                </p>
              ) : (
                <ul className="mt-4 space-y-4">
                  {animation.signalements.map((s) => (
                    <li key={s.id} className="rounded-2xl bg-muted/50 p-4">
                      <p className="text-sm">
                        <strong>{s.signature ? signer(s.signature) : ""}</strong>
                        <span className="text-muted-foreground">
                          {" "}
                          · signalé {s.nombre} fois, la première le {dateHeure(s.signale_le)}
                        </span>
                      </p>
                      <p className="mt-2 whitespace-pre-line break-words">{s.texte}</p>
                      <ul className="mt-2 list-disc pl-5 text-sm font-semibold">
                        {s.motifs.map((motif, i) => (
                          <li key={i} className="break-words">
                            {motif}
                          </li>
                        ))}
                      </ul>
                      {s.decidable ? (
                        <div className="mt-3 flex flex-wrap gap-2">
                          <Button
                            variant="outline"
                            className="h-11 rounded-full px-5 font-bold"
                            disabled={enCours}
                            onClick={() => void agir(() => retablirMessage(s.message_id))}
                          >
                            Rétablir le message
                          </Button>
                          <Button
                            className="h-11 rounded-full bg-logo-red px-5 font-bold hover:bg-logo-red/90"
                            disabled={enCours}
                            onClick={() => setRetrait(s)}
                          >
                            Retirer le message
                          </Button>
                        </div>
                      ) : (
                        <p className="mt-3 text-sm font-semibold text-muted-foreground">
                          Ce message n'est pas d'un élève : l'équipe nationale en décide.
                        </p>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section className="rounded-[1.75rem] bg-white p-5 shadow-card md:p-7">
              <h2 className="text-xl text-logo-blue">Élèves exclus du forum</h2>
              <p className="mt-2 text-sm font-medium text-muted-foreground">
                {animation.exclusions.length === 0
                  ? "Aucun. Pour exclure un élève, ouvre la discussion et choisis « Exclure du forum » sous un de ses messages."
                  : "Ils lisent encore ce forum, sans pouvoir y écrire."}
              </p>
              {animation.exclusions.length > 0 && (
                <ul className="mt-3 divide-y">
                  {animation.exclusions.map((x) => (
                    <li
                      key={x.id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3"
                    >
                      <span className="min-w-0 break-words">
                        <strong>{x.pseudonyme}</strong>
                        <span className="block text-sm text-muted-foreground">{x.motif}</span>
                      </span>
                      {x.par_equipe ? (
                        <span className="text-sm font-semibold text-muted-foreground">
                          Décision de l'équipe
                        </span>
                      ) : (
                        <Button
                          variant="outline"
                          className="h-11 rounded-full px-5 font-bold"
                          disabled={enCours}
                          onClick={() => void agir(() => readmettreDansForum(forum.id, x.id))}
                        >
                          Réadmettre
                        </Button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </div>
      <DialogueDecision
        ouvert={retrait !== null}
        onFerme={() => setRetrait(null)}
        titre="Retirer ce message"
        description="Plus personne ne le lira dans le club."
        bouton="Retirer le message"
        onConfirme={async (motif) => {
          await retirerMessage(retrait!.message_id, motif, retrait!.masque ? "masque" : "visible");
          await recharger();
        }}
      />
    </main>
  );
}
