import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { CheckCircle2, Loader2 } from "lucide-react";
import { useState } from "react";

import { PageCompte } from "@/components/comptes/PageCompte";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  confirmerEmailCollaborateur,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  voirConfirmationEmail,
} from "@/lib/api/client";

// Spec 059 : un collaborateur confirme sa nouvelle adresse. Ouvrir la page ne suffit pas : une messagerie peut ouvrir
// les liens toute seule.
export const Route = createFileRoute("/courriel/confirmer")({
  validateSearch: (search: Record<string, unknown>): { jeton?: string } =>
    typeof search["jeton"] === "string" && /^[A-Za-z0-9_-]{20,100}$/.test(search["jeton"])
      ? { jeton: search["jeton"] }
      : {},
  loaderDeps: ({ search }) => ({ jeton: search.jeton }),
  loader: async ({ deps }) => {
    if (!deps.jeton) return { info: null, panne: false };
    try {
      return { info: await voirConfirmationEmail(deps.jeton), panne: false };
    } catch (e) {
      return { info: null, panne: !(e instanceof ErreurApi && e.statut === 410) };
    }
  },
  head: () => ({
    meta: [
      { title: "Confirmer ton adresse — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
      // Le jeton est dans l'adresse : aucune page suivante ne doit le recevoir.
      { name: "referrer", content: "no-referrer" },
    ],
  }),
  component: ConfirmerAdresse,
});

function ConfirmerAdresse() {
  const { info, panne } = Route.useLoaderData();
  const { jeton } = Route.useSearch();
  const navigate = useNavigate({ from: Route.fullPath });
  const [fait, setFait] = useState(false);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const confirmer = async () => {
    if (!jeton) return;
    setErreur(null);
    setEnCours(true);
    try {
      await confirmerEmailCollaborateur(jeton);
      setFait(true);
      // Le jeton ne reste pas dans l'historique du navigateur.
      await navigate({ search: {}, replace: true });
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  };

  return (
    <PageCompte
      titre="Ta nouvelle"
      accent="adresse e-mail"
      intro="Confirme l'adresse de ton compte de l'espace admin."
    >
      {fait ? (
        <div role="status" className="space-y-4">
          <p className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="size-5 text-primary" /> Ton adresse est confirmée.
          </p>
          <p className="font-medium">Reconnecte-toi avec ta nouvelle adresse ou ton identifiant.</p>
          <Button asChild className="btn-fx h-12 rounded-full px-6 font-bold">
            <Link to="/connexion">Me connecter</Link>
          </Button>
        </div>
      ) : info ? (
        <div className="space-y-4">
          {erreur && (
            <Alert variant="destructive" role="alert">
              <AlertDescription>{erreur}</AlertDescription>
            </Alert>
          )}
          <p className="break-words font-medium">
            Bonjour {info.prenom}, ton compte utilisera l'adresse <strong>{info.email}</strong>.
          </p>
          <Button
            onClick={confirmer}
            disabled={enCours}
            className="btn-fx h-12 w-full rounded-full font-bold"
          >
            {enCours && <Loader2 className="size-4 animate-spin" />} Confirmer
          </Button>
        </div>
      ) : (
        <p role="alert" className="font-semibold">
          {panne
            ? MESSAGE_INDISPONIBLE
            : "Ce lien a expiré ou a déjà servi. Demande un nouveau lien à un super-administrateur."}
        </p>
      )}
    </PageCompte>
  );
}
