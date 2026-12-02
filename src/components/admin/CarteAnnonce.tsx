import { useRouter } from "@tanstack/react-router";
import { AlertTriangle, Globe, Loader2, Megaphone } from "lucide-react";
import { useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { dateHeure } from "@/lib/admin";
import {
  changerAnnonce,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  type EtatAnnonce,
} from "@/lib/api/client";

// Annonce du site officiel (spec 054) : affichée sur la preprod seulement, l'API ne la connaît pas ailleurs.
export function CarteAnnonce({
  initial,
  modifiable = true,
}: {
  initial: EtatAnnonce;
  modifiable?: boolean;
}) {
  const router = useRouter();
  const [etat, setEtat] = useState(initial);
  const [ouvert, setOuvert] = useState(false);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const actif = etat.annonce_active;

  const basculer = async () => {
    setEnCours(true);
    setErreur(null);
    try {
      setEtat(await changerAnnonce(!actif));
      setOuvert(false);
      await router.invalidate();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  };

  return (
    <section
      aria-labelledby="etat-annonce"
      className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-border sm:p-8"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-4">
          <span
            className={`inline-flex size-12 shrink-0 items-center justify-center rounded-2xl ${
              actif ? "bg-sun/25 text-logo-red" : "bg-primary/10 text-primary"
            }`}
          >
            {actif ? <Megaphone className="size-6" /> : <Globe className="size-6" />}
          </span>
          <div className="min-w-0">
            <h2 id="etat-annonce" className="text-xl text-logo-blue">
              {actif ? "Annonce du site officiel active" : "Annonce du site officiel"}
            </h2>
            <p className="mt-1 max-w-xl font-medium text-muted-foreground">
              {actif
                ? `Depuis le ${dateHeure(etat.annonce_le)} (UTC), la bêta affiche « Le site officiel est en ligne sur clubsante.org ».`
                : "Remplace toutes les pages de la bêta par « Le site officiel est en ligne sur clubsante.org », avec un lien pour s'y rendre."}
            </p>
          </div>
        </div>
        {modifiable && (
          <Button
            onClick={() => setOuvert(true)}
            variant={actif ? "outline" : "default"}
            className="btn-fx h-11 rounded-full px-5 font-bold"
          >
            {actif ? "Désactiver l'annonce" : "Activer l'annonce"}
          </Button>
        )}
      </div>

      <p className="mt-6 rounded-2xl bg-mist-soft p-4 text-sm font-medium text-ink/80">
        <strong className="text-ink">Gardent la bêta, une fois connectés :</strong> l'équipe de
        l'administration et les comptes de test preprod.admin, preprod.encadreur, preprod.eleve et
        preprod.president. Rien n'est supprimé. Cette option n'existe que sur la preprod.
      </p>

      <Dialog open={ouvert} onOpenChange={(o) => !enCours && setOuvert(o)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{actif ? "Désactiver l'annonce ?" : "Activer l'annonce ?"}</DialogTitle>
            <DialogDescription>
              {actif
                ? "La bêta redeviendra accessible à tous."
                : "Les visiteurs, élèves et encadreurs ne verront plus que l'annonce. L'équipe et les comptes de test continueront à utiliser la bêta."}
            </DialogDescription>
          </DialogHeader>
          {erreur && (
            <Alert variant="destructive">
              <AlertTriangle className="size-4" />
              <AlertDescription>{erreur}</AlertDescription>
            </Alert>
          )}
          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              onClick={() => setOuvert(false)}
              disabled={enCours}
              className="rounded-full font-bold"
            >
              Annuler
            </Button>
            <Button onClick={basculer} disabled={enCours} className="btn-fx rounded-full font-bold">
              {enCours && <Loader2 className="size-4 animate-spin" />}
              Confirmer
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </section>
  );
}
