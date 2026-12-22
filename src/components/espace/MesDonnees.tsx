import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "@tanstack/react-router";
import { Loader2, ShieldCheck, Trash2 } from "lucide-react";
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
import { Label } from "@/components/ui/label";
import { CLE_MOI, useMoi } from "@/hooks/use-moi";
import {
  demanderEffacement,
  ErreurApi,
  garderMonCompte,
  MESSAGE_INDISPONIBLE,
} from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";

// Mes données (specs 063 et 079) : supprimer mon compte, après validation de l'équipe. La case d'opposition aux
// classements n'existe plus : on s'oppose par écrit.
export function MesDonnees() {
  const { data: moi } = useMoi();
  const [supprimer, setSupprimer] = useState(false);
  if (!moi || moi.role === "admin") return null;
  const classe = moi.role === "eleve" || moi.role === "encadreur";

  return (
    <section
      aria-labelledby="mes-donnees"
      className="mt-6 rounded-3xl bg-white p-6 shadow-card ring-1 ring-border"
    >
      <h2 id="mes-donnees" className="flex items-center gap-2 text-2xl">
        <ShieldCheck aria-hidden className="size-6 text-logo-blue" />
        <span className="text-logo-blue">Mes</span> <span className="text-primary">données</span>
      </h2>
      {classe && (
        <p className="mt-4 text-sm font-medium text-muted-foreground">
          Tu ne veux pas apparaître dans les classements publics ? Écris à l'équipe des Clubs Santé,
          ou demande à un parent d'écrire : un responsable te masquera. Tes points comptent toujours
          pour toi et pour ton club.
        </p>
      )}
      <div className="mt-6 border-t pt-5">
        {moi.suppression_demandee_le ? (
          <DemandeEnCours depuis={moi.suppression_demandee_le} />
        ) : (
          <>
            <p className="text-sm font-medium text-muted-foreground">
              Tu peux demander la suppression de ton compte. Une fois ta demande acceptée par
              l'équipe, tu as 30 jours pour changer d'avis.
            </p>
            <Button
              variant="outline"
              className="mt-3 rounded-full font-bold text-destructive"
              onClick={() => setSupprimer(true)}
            >
              <Trash2 className="size-4" /> Supprimer mon compte
            </Button>
          </>
        )}
      </div>
      <DialogueSuppression ouvert={supprimer} onOuvert={setSupprimer} />
    </section>
  );
}

function DemandeEnCours({ depuis }: { depuis: string }) {
  const client = useQueryClient();
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const retirer = async () => {
    setErreur(null);
    setEnCours(true);
    try {
      await garderMonCompte();
      await client.invalidateQueries({ queryKey: CLE_MOI });
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  };

  return (
    <div className="space-y-3">
      <Alert role="status">
        <AlertDescription>
          Ta demande de suppression est envoyée à l'équipe depuis le {dateCourte(depuis)}. Ton
          compte reste ouvert en attendant.
        </AlertDescription>
      </Alert>
      <Button
        variant="outline"
        className="rounded-full font-bold"
        disabled={enCours}
        onClick={() => void retirer()}
      >
        {enCours && <Loader2 className="size-4 animate-spin" />} Retirer ma demande
      </Button>
      {erreur && (
        <Alert variant="destructive">
          <AlertDescription>{erreur}</AlertDescription>
        </Alert>
      )}
    </div>
  );
}

function DialogueSuppression({
  ouvert,
  onOuvert,
}: {
  ouvert: boolean;
  onOuvert: (ouvert: boolean) => void;
}) {
  const client = useQueryClient();
  const router = useRouter();
  const [motDePasse, setMotDePasse] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoyee, setEnvoyee] = useState(false);
  const [prevu, setPrevu] = useState<string | null>(null);

  const fermer = (o: boolean) => {
    if (o) return onOuvert(true);
    // Délai déjà ouvert : la session est fermée, on quitte l'espace sans rien garder en cache.
    if (prevu) {
      client.clear();
      client.setQueryData(CLE_MOI, null);
      void router.navigate({ to: "/", replace: true });
    } else if (envoyee) {
      void client.invalidateQueries({ queryKey: CLE_MOI });
    }
    setMotDePasse("");
    setErreur(null);
    setEnvoyee(false);
    setPrevu(null);
    onOuvert(false);
  };

  const envoyer = async () => {
    setErreur(null);
    setEnCours(true);
    try {
      const reponse = await demanderEffacement(motDePasse);
      setEnvoyee(true);
      setPrevu(reponse.effacement_prevu_le ?? null);
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  };

  return (
    <Dialog open={ouvert} onOpenChange={fermer}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Supprimer mon compte</DialogTitle>
          <DialogDescription>
            Ta demande part à l'équipe. Une fois acceptée, tu as 30 jours pour changer d'avis :
            reconnecte-toi et choisis « Garder mon compte ».
          </DialogDescription>
        </DialogHeader>
        {envoyee ? (
          <div className="space-y-4">
            <Alert role="status">
              <AlertDescription>
                {prevu
                  ? `C'est noté : ton compte sera effacé le ${dateCourte(prevu)}. Tu es déconnecté de tous tes appareils.`
                  : "Ta demande est envoyée à l'équipe. Ton compte reste ouvert en attendant."}
              </AlertDescription>
            </Alert>
            <Button className="w-full rounded-full font-bold" onClick={() => fermer(false)}>
              Fermer
            </Button>
          </div>
        ) : (
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              if (!enCours && motDePasse) void envoyer();
            }}
          >
            <ul className="list-disc space-y-1 pl-5 text-sm text-ink/80">
              <li>
                Effacés : ton nom, ton e-mail, ton téléphone, ta fiche d'adhésion et ton profil.
              </li>
              <li>
                Gardés sans ton nom : tes articles, commentaires et messages publiés, signés «
                Ancien membre ». Retire-les avant si tu ne veux pas qu'ils restent.
              </li>
              <li>Ta carte et ton certificat ne seront plus valides.</li>
            </ul>
            <div className="space-y-2">
              <Label htmlFor="mot-de-passe-suppression">Ton mot de passe</Label>
              <input
                id="mot-de-passe-suppression"
                type="password"
                value={motDePasse}
                onChange={(e) => setMotDePasse(e.target.value)}
                autoComplete="current-password"
                required
                className="w-full rounded-xl border border-input bg-white px-3 py-2 text-sm"
              />
            </div>
            {erreur && (
              <Alert variant="destructive">
                <AlertDescription>{erreur}</AlertDescription>
              </Alert>
            )}
            <div className="flex flex-wrap justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                className="rounded-full"
                onClick={() => fermer(false)}
              >
                Annuler
              </Button>
              <Button
                type="submit"
                variant="destructive"
                className="rounded-full"
                disabled={enCours || !motDePasse}
              >
                {enCours && <Loader2 className="size-4 animate-spin" />} Supprimer mon compte
              </Button>
            </div>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
