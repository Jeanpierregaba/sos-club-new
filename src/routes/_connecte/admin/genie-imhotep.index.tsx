import { createFileRoute, Link, useRouter } from "@tanstack/react-router";
import { CalendarDays, Plus } from "lucide-react";
import { useState } from "react";

import { DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { EnTeteAdmin } from "@/components/admin/EnTeteAdmin";
import { FormEdition } from "@/components/genie-imhotep/FormEdition";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Button } from "@/components/ui/button";
import { peutNational } from "@/lib/admin";
import {
  chargerEditionsGenie,
  creerEditionGenie,
  modifierEditionGenie,
  type EditionGenieAdmin,
} from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";
import { entreeDe, saisieDe, saisieVide, type SaisieEdition } from "@/lib/genie-imhotep";

// Les éditions du championnat (spec 068). L'équipe nationale les crée et fixe leurs dates ; une DRE les consulte.
export const Route = createFileRoute("/_connecte/admin/genie-imhotep/")({
  gcTime: 0,
  loader: () => chargerEditionsGenie(),
  head: () => ({
    meta: [{ title: "Génie Imhotep — Administration" }, { name: "robots", content: "noindex" }],
  }),
  errorComponent: ServiceIndisponible,
  component: Editions,
});

function Editions() {
  const { editions } = Route.useLoaderData();
  const { admin } = Route.useRouteContext();
  const router = useRouter();
  const createur = peutNational(admin, "genie_imhotep", "creer");
  const organisateur = peutNational(admin, "genie_imhotep", "modifier");
  const suivant = Math.max(1, ...editions.map((e) => e.numero)) + 1;

  const [nouvelle, setNouvelle] = useState<SaisieEdition | null>(null);
  const [modifiee, setModifiee] = useState<{
    edition: EditionGenieAdmin;
    saisie: SaisieEdition;
  } | null>(null);

  return (
    <div className="space-y-6">
      <EnTeteAdmin
        sur="Compétition nationale"
        bleu="Championnat"
        vert="Génie Imhotep"
        actions={
          createur && (
            <Button onClick={() => setNouvelle(saisieVide(suivant))}>
              <Plus className="size-4" /> Nouvelle édition
            </Button>
          )
        }
      >
        Chaque édition ouvre les inscriptions des clubs sur ses dates. Les encadrants rattachés
        remplissent la fiche officielle ; l'équipe la valide ou la renvoie avec un motif.
      </EnTeteAdmin>

      {editions.length === 0 ? (
        <p className="rounded-3xl bg-white p-6 font-medium text-muted-foreground ring-1 ring-border">
          Aucune édition pour l'instant.
        </p>
      ) : (
        <ul className="grid gap-4 md:grid-cols-2">
          {editions.map((e) => (
            <li key={e.id} className="rounded-3xl bg-white p-6 shadow-card ring-1 ring-border">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-2xl text-logo-blue">
                    {e.numero}
                    <sup>e</sup> édition
                  </h2>
                  <p className="font-bold text-muted-foreground">{e.annee_scolaire}</p>
                </div>
                <EtatEdition edition={e} />
              </div>
              <p className="mt-4 flex items-start gap-2 text-sm font-medium text-ink/80">
                <CalendarDays className="mt-0.5 size-4 shrink-0 text-logo-blue" aria-hidden />
                {e.inscriptions_du && e.inscriptions_au
                  ? `Inscriptions du ${dateCourte(e.inscriptions_du)} au ${dateCourte(e.inscriptions_au)}`
                  : "Dates d'inscription à fixer"}
                {e.coup_envoi && ` · coup d'envoi le ${dateCourte(e.coup_envoi)}`}
              </p>
              <p className="mt-2 text-sm font-medium text-ink/80">
                {e.inscriptions.envoyees} à valider · {e.inscriptions.validees} validées ·{" "}
                {e.inscriptions.a_corriger} à corriger · {e.inscriptions.brouillons} brouillons
              </p>
              {e.champion && (
                <p className="mt-2 text-sm font-bold text-primary">Champion : {e.champion}</p>
              )}
              <div className="mt-5 flex flex-wrap gap-2">
                <Button asChild variant="outline">
                  <Link to="/admin/genie-imhotep/$editionId" params={{ editionId: e.id }}>
                    Voir les inscriptions
                  </Link>
                </Button>
                {organisateur && !e.close_le && (
                  <Button
                    variant="ghost"
                    onClick={() => setModifiee({ edition: e, saisie: saisieDe(e) })}
                  >
                    Modifier les dates
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <DialogueFormulaire
        ouvert={nouvelle !== null}
        onOuvert={(o) => !o && setNouvelle(null)}
        titre="Nouvelle édition"
        description="Sans dates, l'édition reste en préparation : aucun club ne peut encore s'inscrire."
        bouton="Créer l'édition"
        onEnvoie={async () => {
          await creerEditionGenie(entreeDe(nouvelle!));
          await router.invalidate();
        }}
      >
        {nouvelle && <FormEdition saisie={nouvelle} onSaisie={setNouvelle} />}
      </DialogueFormulaire>

      <DialogueFormulaire
        ouvert={modifiee !== null}
        onOuvert={(o) => !o && setModifiee(null)}
        titre={modifiee ? `${modifiee.edition.numero}e édition` : ""}
        description={
          modifiee && totalInscriptions(modifiee.edition) > 0
            ? "Des clubs sont inscrits : seules la clôture des inscriptions, à repousser, et le coup d'envoi peuvent changer."
            : "Les clubs s'inscrivent entre ces deux dates, incluses."
        }
        bouton="Enregistrer"
        onEnvoie={async () => {
          await modifierEditionGenie(modifiee!.edition.id, {
            version: modifiee!.edition.version,
            ...entreeDe(modifiee!.saisie),
          });
          await router.invalidate();
        }}
      >
        {modifiee && (
          <FormEdition
            saisie={modifiee.saisie}
            onSaisie={(saisie) => setModifiee({ ...modifiee, saisie })}
            figee={totalInscriptions(modifiee.edition) > 0}
          />
        )}
      </DialogueFormulaire>
    </div>
  );
}

const totalInscriptions = (e: EditionGenieAdmin) =>
  e.inscriptions.brouillons +
  e.inscriptions.envoyees +
  e.inscriptions.validees +
  e.inscriptions.a_corriger;

function EtatEdition({ edition }: { edition: EditionGenieAdmin }) {
  const [libelle, classe] = edition.close_le
    ? ["Close", "bg-mist text-muted-foreground"]
    : edition.ouverte
      ? ["Inscriptions ouvertes", "bg-primary/10 text-primary"]
      : edition.inscriptions_du
        ? ["Inscriptions fermées", "bg-sun/30 text-ink"]
        : ["En préparation", "bg-mist text-muted-foreground"];
  return (
    <span className={`rounded-full px-3 py-1 text-xs font-extrabold ${classe}`}>{libelle}</span>
  );
}
