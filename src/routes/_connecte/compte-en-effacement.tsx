import { useQueryClient } from "@tanstack/react-query";
import { createFileRoute, redirect, useRouter } from "@tanstack/react-router";
import { Loader2 } from "lucide-react";
import { useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { useDeconnexion } from "@/hooks/use-deconnexion";
import { CLE_MOI } from "@/hooks/use-moi";
import { ErreurApi, garderMonCompte, MESSAGE_INDISPONIBLE } from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";

// Spec 063 : pendant les 30 jours qui suivent une demande de suppression, le compte ne peut que se garder.
export const Route = createFileRoute("/_connecte/compte-en-effacement")({
  beforeLoad: ({ context }) => {
    if (!context.moi.effacement_prevu_le) throw redirect({ to: "/mon-espace" });
    return { prevu: context.moi.effacement_prevu_le };
  },
  head: () => ({ meta: [{ title: "Ton compte va être effacé · Clubs Santé" }] }),
  component: CompteEnEffacement,
});

function CompteEnEffacement() {
  const { prevu } = Route.useRouteContext();
  const client = useQueryClient();
  const router = useRouter();
  const { seDeconnecter, erreur: erreurSortie, enCours: sortie } = useDeconnexion();
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const garder = async () => {
    setErreur(null);
    setEnCours(true);
    try {
      await garderMonCompte();
      await client.invalidateQueries({ queryKey: CLE_MOI });
      await router.invalidate();
      await router.navigate({ to: "/mon-espace", replace: true });
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
      setEnCours(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-mist-soft px-4 py-10">
      <section className="w-full max-w-lg rounded-3xl bg-card p-6 text-center shadow-card sm:p-8">
        <h1 className="text-3xl text-logo-blue">
          Ton compte sera effacé le <span className="text-primary">{dateCourte(prevu)}</span>
        </h1>
        <p className="mt-4 font-medium text-muted-foreground">
          Tu as demandé la suppression de ton compte. Tu peux encore changer d'avis : garde ton
          compte et tout redevient comme avant.
        </p>
        <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-center">
          <Button
            className="rounded-full font-bold"
            disabled={enCours}
            onClick={() => void garder()}
          >
            {enCours && <Loader2 className="size-4 animate-spin" />} Garder mon compte
          </Button>
          <Button
            variant="outline"
            className="rounded-full font-bold"
            disabled={sortie}
            onClick={() => void seDeconnecter()}
          >
            Me déconnecter
          </Button>
        </div>
        {(erreur ?? erreurSortie) && (
          <Alert variant="destructive" className="mt-4 text-left">
            <AlertDescription>{erreur ?? erreurSortie}</AlertDescription>
          </Alert>
        )}
      </section>
    </main>
  );
}
