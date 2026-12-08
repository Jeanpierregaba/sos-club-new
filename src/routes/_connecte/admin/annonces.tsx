import { createFileRoute, redirect, useRouter } from "@tanstack/react-router";
import { ExternalLink, Pencil, Plus, Square, Trash2 } from "lucide-react";
import { useState } from "react";

import { DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { ChampsAnnonce } from "@/components/annonces/ChampsAnnonce";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { peutNational } from "@/lib/admin";
import {
  champsDe,
  ETATS_ANNONCE,
  heureLome,
  saisieDe,
  saisieVide,
  type SaisieAnnonce,
} from "@/lib/annonces-admin";
import {
  arreterAnnonce,
  chargerAnnonces,
  creerAnnonce,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  modifierAnnonce,
  remplacerImageAnnonce,
  supprimerAnnonce,
  type AnnonceAdmin,
} from "@/lib/api/client";

export const Route = createFileRoute("/_connecte/admin/annonces")({
  beforeLoad: ({ context }) => {
    if (!peutNational(context.admin, "annonces", "consulter")) throw redirect({ to: "/admin" });
  },
  gcTime: 0,
  loader: () => chargerAnnonces(),
  errorComponent: ServiceIndisponible,
  component: Annonces,
});

function Annonces() {
  const { annonces } = Route.useLoaderData();
  const { admin } = Route.useRouteContext();
  const router = useRouter();
  // null : fermé ; "nouvelle" : création ; sinon l'annonce modifiée.
  const [edition, setEdition] = useState<null | "nouvelle" | AnnonceAdmin>(null);
  const [saisie, setSaisie] = useState<SaisieAnnonce>(saisieVide);
  const [fichier, setFichier] = useState<File | null>(null);
  const [progression, setProgression] = useState<number | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  // Une action à la fois : un double clic renverrait une version périmée (409).
  const [occupe, setOccupe] = useState(false);
  const modifiable = peutNational(admin, "annonces", "modifier");

  const ouvrir = (cible: "nouvelle" | AnnonceAdmin) => {
    setSaisie(cible === "nouvelle" ? saisieVide() : saisieDe(cible));
    setFichier(null);
    setProgression(null);
    setEdition(cible);
  };

  async function agir(action: () => Promise<unknown>) {
    setErreur(null);
    setOccupe(true);
    try {
      await action();
      await router.invalidate();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setOccupe(false);
    }
  }

  async function enregistrer() {
    try {
      if (edition === "nouvelle") {
        if (!fichier) throw new ErreurApi(422, "Choisis l'image de l'annonce.");
        await creerAnnonce(champsDe(saisie), fichier, setProgression);
      } else if (edition) {
        const modifiee = await modifierAnnonce(
          edition.id,
          edition.version,
          champsDe(saisie, edition),
        );
        // Si l'envoi de l'image échoue, un nouvel essai repart de la version enregistrée.
        setEdition(modifiee);
        if (fichier)
          await remplacerImageAnnonce(modifiee.id, modifiee.version, fichier, setProgression);
      }
    } finally {
      setProgression(null);
      await router.invalidate();
    }
  }

  return (
    <div className="space-y-6">
      <EnTeteAdmin
        sur="Annonces"
        bleu="Annonces"
        vert="en popup"
        actions={
          peutNational(admin, "annonces", "creer") && (
            <Button className="rounded-full font-bold" onClick={() => ouvrir("nouvelle")}>
              <Plus className="size-4" /> Nouvelle annonce
            </Button>
          )
        }
      >
        Une image qui s'ouvre sur le site pendant sa période, une fois par visite : un événement,
        une rencontre, une campagne. Si deux périodes se chevauchent, seule la plus récente
        s'affiche.
      </EnTeteAdmin>

      {erreur && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{erreur}</AlertDescription>
        </Alert>
      )}

      {annonces.length === 0 ? (
        <p className="rounded-3xl bg-white p-8 text-center font-semibold shadow-card">
          Aucune annonce pour l'instant.
        </p>
      ) : (
        <ul className="grid gap-3">
          {annonces.map((a) => (
            <li
              key={a.id}
              className="flex flex-wrap items-start gap-4 rounded-2xl bg-white p-4 shadow-card"
            >
              <img
                src={a.vignette}
                alt={a.texte_alternatif}
                className="h-28 w-28 shrink-0 rounded-xl bg-muted object-contain"
              />
              <div className="min-w-0 flex-1 basis-64 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-ink">{a.titre}</span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-extrabold ${ETATS_ANNONCE[a.etat].classe}`}
                  >
                    {ETATS_ANNONCE[a.etat].libelle}
                  </span>
                </div>
                <p className="text-sm text-muted-foreground">
                  Du {heureLome(a.debut)} au {heureLome(a.fin)}
                </p>
                <p className="text-sm">{a.texte_alternatif}</p>
                {a.lien && (
                  <p className="flex items-center gap-1 text-sm text-logo-blue">
                    <ExternalLink className="size-3.5" /> {a.lien}
                  </p>
                )}
              </div>
              {modifiable && (
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="outline"
                    className="rounded-full font-bold"
                    onClick={() => ouvrir(a)}
                  >
                    <Pencil className="size-4" /> Modifier
                  </Button>
                  {a.etat === "en_cours" && (
                    <Button
                      variant="outline"
                      className="rounded-full font-bold"
                      disabled={occupe}
                      onClick={() => {
                        if (window.confirm("Retirer cette annonce du site dès maintenant ?"))
                          void agir(() => arreterAnnonce(a.id, a.version));
                      }}
                    >
                      <Square className="size-4" /> Arrêter maintenant
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    className="rounded-full font-bold text-logo-red"
                    disabled={occupe}
                    onClick={() => {
                      if (window.confirm("Supprimer cette annonce et son image ? C'est définitif."))
                        void agir(() => supprimerAnnonce(a.id, a.version));
                    }}
                  >
                    <Trash2 className="size-4" /> Supprimer
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      <DialogueFormulaire
        ouvert={edition !== null}
        onOuvert={(o) => {
          if (!o) setEdition(null);
        }}
        titre={edition === "nouvelle" ? "Nouvelle annonce" : "Modifier l'annonce"}
        description="Elle s'affiche sur tout le site dès son début, sans relecture : vérifie l'image et les dates."
        bouton="Enregistrer"
        onEnvoie={enregistrer}
      >
        <ChampsAnnonce
          saisie={saisie}
          onChange={setSaisie}
          onFichier={setFichier}
          imageObligatoire={edition === "nouvelle"}
          progression={progression}
        />
      </DialogueFormulaire>
    </div>
  );
}
