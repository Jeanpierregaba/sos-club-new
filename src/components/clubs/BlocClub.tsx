import { Link } from "@tanstack/react-router";
import { ArrowRight, CircleAlert, Crown, Hourglass, ShieldCheck, Users } from "lucide-react";
import { useState } from "react";

import { DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { Button } from "@/components/ui/button";
import { redemanderAffiliation, type AdhesionResume, type ClubResume } from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";
import { SEUIL_ELEVES, SEUIL_ENCADREURS, STATUTS_CLUB } from "@/lib/clubs";

// Le bloc « Mon club » de l'espace élève (spec 033) : le club de son établissement, né et activé seul au seuil de
// 3 encadreurs et 21 élèves confirmés, l'état de son affiliation, et la présidence.
export function BlocClub({
  club,
  affiliation,
  onRafraichir,
}: {
  club: ClubResume | null;
  affiliation: AdhesionResume | null;
  onRafraichir: () => Promise<unknown>;
}) {
  if (club === null) {
    return (
      <section
        id="etat-vide"
        aria-labelledby="titre-club"
        className="mt-6 rounded-3xl bg-white p-6 shadow-card ring-1 ring-border"
      >
        <h2 id="titre-club" className="text-2xl">
          <span className="text-logo-blue">Mon</span> <span className="text-primary">club</span>
        </h2>
        <p className="mt-2 max-w-2xl font-medium text-ink/80">
          Le Club Santé de ton établissement n'est pas encore ouvert sur la plateforme. Il s'ouvre
          tout seul dès que des élèves et des encadrants de ton établissement s'inscrivent.
        </p>
      </section>
    );
  }

  const statut = STATUTS_CLUB[club.statut];
  const enService = club.statut === "actif" || club.statut === "en_regularisation";

  return (
    <section
      aria-labelledby="titre-club"
      className="mt-6 rounded-3xl bg-white p-6 shadow-card ring-1 ring-border"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="titre-club" className="text-2xl">
            <span className="text-logo-blue">Mon</span> <span className="text-primary">club</span>
          </h2>
          <p className="mt-1 text-lg font-extrabold text-ink">{club.nom}</p>
          <p className="text-sm font-medium text-muted-foreground">
            {club.etablissement.iesg} · {club.etablissement.dre}
          </p>
        </div>
        <span className={`rounded-full px-3 py-1 text-sm font-extrabold ${statut.classe}`}>
          {statut.libelle}
        </span>
      </div>

      <EtatAffiliation affiliation={affiliation} onRafraichir={onRafraichir} />

      {club.statut === "en_constitution" && (
        <p className="mt-4 rounded-2xl bg-mist-soft px-4 py-3 text-sm font-medium text-ink/80">
          Ton club s'active tout seul dès que {SEUIL_ENCADREURS} encadrants et {SEUIL_ELEVES} élèves
          de ton établissement sont confirmés. Invite tes camarades à s'inscrire !
        </p>
      )}
      {club.statut === "en_regularisation" && club.regularisation_jusquau && (
        <p className="mt-4 rounded-2xl bg-sun/25 px-4 py-3 text-sm font-semibold text-ink">
          Ton club est passé sous le seuil de {SEUIL_ENCADREURS} encadrants et {SEUIL_ELEVES}{" "}
          élèves. Il a jusqu'au {dateCourte(club.regularisation_jusquau)} pour le retrouver, sinon
          il sera suspendu.
        </p>
      )}
      {club.statut === "suspendu" && (
        <p className="mt-4 rounded-2xl bg-logo-red/10 px-4 py-3 text-sm font-semibold text-ink">
          Ton club est suspendu : il ne publie plus et ne gagne plus de points. Tes points à toi
          restent. Il redevient actif dès qu'il retrouve {SEUIL_ENCADREURS} encadrants et{" "}
          {SEUIL_ELEVES} élèves confirmés.
        </p>
      )}

      {club.statut !== "en_constitution" && (
        <div className="mt-4 space-y-4">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm font-semibold text-muted-foreground">
            {club.actif_le && (
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck aria-hidden className="size-4 text-primary" />
                Actif depuis le {dateCourte(club.actif_le)}
              </span>
            )}
            <Link
              to="/clubs/$id"
              params={{ id: club.id }}
              className="inline-flex items-center gap-1 font-bold text-logo-blue hover:underline"
            >
              Voir la fiche publique <ArrowRight aria-hidden className="size-4" />
            </Link>
          </div>

          {club.president && (
            <div className="rounded-2xl border p-4">
              <p className="flex items-center gap-2 font-bold text-ink">
                <Crown aria-hidden className="size-5 text-primary" /> Tu présides ce club
              </p>
              <p className="mt-1 text-sm font-medium text-muted-foreground">
                Les encadrants de ton club désignent le président et attribuent les postes du
                bureau. Pour passer la main, parles-en à l'un d'eux.
              </p>
            </div>
          )}

          {(club.president || affiliation?.etat === "active") && (
            <Link
              to="/mon-club"
              className="btn-fx inline-flex h-11 items-center gap-2 self-start rounded-full bg-primary px-5 text-sm font-bold text-primary-foreground"
            >
              {club.president && enService ? "Gérer mon club" : "Voir mon club"}
              <ArrowRight className="size-4" />
            </Link>
          )}
        </div>
      )}
    </section>
  );
}

// L'affiliation de l'élève au club de son établissement : confirmée par un encadreur du club (par l'équipe s'il n'y en a pas).
function EtatAffiliation({
  affiliation,
  onRafraichir,
}: {
  affiliation: AdhesionResume | null;
  onRafraichir: () => Promise<unknown>;
}) {
  const [redemande, setRedemande] = useState(false);
  if (affiliation === null) return null;
  if (affiliation.etat === "active") {
    return (
      <p className="mt-4 flex items-center gap-2 text-sm font-bold text-primary">
        <Users aria-hidden className="size-4" /> Tu es membre confirmé de ce club.
      </p>
    );
  }
  if (affiliation.etat === "en_attente_validation" || affiliation.etat === "en_attente_president") {
    return (
      <div className="mt-4 flex items-start gap-3 rounded-2xl bg-sun/20 p-4">
        <Hourglass aria-hidden className="mt-0.5 size-5 shrink-0 text-ink" />
        <p className="font-semibold text-ink">
          Ton affiliation attend la confirmation d'un encadrant de ton établissement. D'ici là, tu
          peux jouer à 3 quiz, sans gagner de points ni passer la certification.
        </p>
      </div>
    );
  }
  const motif =
    affiliation.etat === "refusee" ? affiliation.motif_refus : affiliation.motif_retrait;
  return (
    <div className="mt-4 flex items-start gap-3 rounded-2xl bg-logo-red/10 p-4">
      <CircleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-logo-red" />
      <div>
        <p className="font-bold text-ink">
          {affiliation.etat === "refusee"
            ? "Affiliation refusée"
            : "Tu ne fais plus partie du club"}
        </p>
        {motif && <p className="mt-1 font-medium text-ink/80">Motif : {motif}</p>}
        <p className="mt-1 text-sm font-medium text-muted-foreground">
          Parles-en à un encadrant de ton établissement, puis redemande ton affiliation : elle
          repartira en attente de confirmation.
        </p>
        <Button
          variant="outline"
          onClick={() => setRedemande(true)}
          className="mt-3 rounded-full font-bold"
        >
          Redemander mon affiliation
        </Button>
        <DialogueFormulaire
          ouvert={redemande}
          onOuvert={setRedemande}
          titre="Redemander ton affiliation ?"
          description="Un encadrant de ton établissement, ou l'équipe, confirmera ta demande."
          bouton="Redemander"
          onEnvoie={async () => {
            await redemanderAffiliation();
            await onRafraichir();
          }}
        />
      </div>
    </div>
  );
}
