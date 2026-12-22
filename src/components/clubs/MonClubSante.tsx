import { Link } from "@tanstack/react-router";
import {
  ArrowRight,
  CalendarClock,
  Check,
  Crown,
  MapPin,
  Undo2,
  UserMinus,
  UserX,
  X,
} from "lucide-react";
import { useState } from "react";

import { Champ, CHAMP_ADMIN, DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { ReinitialiserMembre } from "@/components/clubs/ReinitialiserMembre";
import { Button } from "@/components/ui/button";
import {
  attribuerPoste,
  annulerRetraitAffiliation,
  deciderAffiliation,
  ErreurApi,
  designerPresident,
  retirerPoste,
  signalerDesistement,
  type AffiliationDuClub,
  type AffiliationsDuClub,
  type MembreEquipe,
  type MonClubSante,
  type Poste,
} from "@/lib/api/client";
import { GROUPES_DU_BUREAU, STATUTS_CLUB } from "@/lib/clubs";
import { dateCourte } from "@/lib/dates";
import { libelleClasse } from "@/lib/classes";
import { libelleFonction } from "@/lib/fonctions";

/** Un élève, vu par ses encadrants : le prénom et le nom de son compte (spec 071, ADR-0022). */
const nomEleve = (eleve: { prenom: string; nom: string }) => `${eleve.prenom} ${eleve.nom}`;

const LIBELLES_SIGNALEMENT = {
  en_attente: "En attente de l'équipe",
  confirme: "Confirmé",
  rejete: "Rejeté",
} as const;

function Jauge({ libelle, valeur, seuil }: { libelle: string; valeur: number; seuil: number }) {
  const atteint = valeur >= seuil;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2 text-sm font-bold">
        <span className="text-ink">{libelle}</span>
        <span className={atteint ? "text-primary" : "text-ink/70"}>
          {valeur} / {seuil}
        </span>
      </div>
      <div
        className="mt-1 h-2.5 overflow-hidden rounded-full bg-mist"
        role="progressbar"
        aria-label={libelle}
        aria-valuemin={0}
        aria-valuemax={seuil}
        aria-valuenow={Math.min(valeur, seuil)}
      >
        <div
          className={`h-full rounded-full ${atteint ? "bg-primary" : "bg-logo-blue"}`}
          style={{ width: `${Math.min(100, Math.round((valeur / seuil) * 100))}%` }}
        />
      </div>
    </div>
  );
}

function MessageStatut({ club }: { club: MonClubSante }) {
  const { seuils } = club;
  if (club.statut === "en_constitution")
    return (
      <p className="rounded-2xl bg-mist-soft px-4 py-3 text-sm font-medium text-ink/80">
        Le club s'active tout seul dès qu'il réunit {seuils.encadreurs} encadrants et{" "}
        {seuils.eleves} élèves confirmés. Confirme les élèves de ton établissement pour l'y aider.
      </p>
    );
  if (club.statut === "en_regularisation" && club.regularisation_jusquau)
    return (
      <p className="flex items-start gap-2 rounded-2xl bg-sun/25 px-4 py-3 text-sm font-semibold text-ink">
        <CalendarClock aria-hidden className="mt-0.5 size-4 shrink-0" />
        Le club est passé sous le seuil. Il a jusqu'au {dateCourte(
          club.regularisation_jusquau,
        )}{" "}
        pour retrouver {seuils.encadreurs} encadrants et {seuils.eleves} élèves, sinon il sera
        suspendu.
      </p>
    );
  if (club.statut === "suspendu")
    return (
      <p className="rounded-2xl bg-logo-red/10 px-4 py-3 text-sm font-semibold text-ink">
        Le club est suspendu : il ne publie plus et ne gagne plus de points. Il redevient actif dès
        qu'il retrouve {seuils.encadreurs} encadrants et {seuils.eleves} élèves confirmés.
      </p>
    );
  return null;
}

// Le résumé de « Mon Club Santé » dans l'espace de l'encadreur (spec 033).
export function ResumeClubSante({ club }: { club: MonClubSante | null }) {
  if (club === null)
    return (
      <p className="rounded-3xl bg-mist-soft p-6 font-medium text-muted-foreground">
        Ton club n'a pas pu être chargé : recharge la page.
      </p>
    );
  const statut = STATUTS_CLUB[club.statut];
  return (
    <section
      aria-labelledby="titre-mon-club-sante"
      className="rounded-3xl bg-white p-6 shadow-card ring-1 ring-border"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 id="titre-mon-club-sante" className="text-2xl">
          <span className="text-logo-blue">Mon Club</span>{" "}
          <span className="text-primary">Santé</span>
        </h2>
        <span className={`rounded-full px-3 py-1 text-sm font-extrabold ${statut.classe}`}>
          {statut.libelle}
        </span>
      </div>
      <p className="mt-1 font-extrabold text-ink">{club.nom}</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <Jauge libelle="Encadrants" valeur={club.nb_encadreurs} seuil={club.seuils.encadreurs} />
        <Jauge libelle="Élèves confirmés" valeur={club.nb_eleves} seuil={club.seuils.eleves} />
      </div>
      <div className="mt-4">
        <MessageStatut club={club} />
      </div>
      <Link
        to="/mon-club-sante"
        className="btn-fx mt-4 inline-flex h-11 items-center gap-2 rounded-full bg-primary px-5 text-sm font-bold text-primary-foreground"
      >
        Ouvrir Mon Club Santé
        {club.a_confirmer > 0 &&
          ` · ${club.a_confirmer} élève${club.a_confirmer > 1 ? "s" : ""} à confirmer`}
        <ArrowRight className="size-4" />
      </Link>
    </section>
  );
}

function Carte({ titre, children }: { titre: [string, string]; children: React.ReactNode }) {
  return (
    <section className="rounded-3xl bg-white p-6 shadow-card ring-1 ring-border">
      <h2 className="text-2xl">
        <span className="text-logo-blue">{titre[0]}</span>{" "}
        <span className="text-primary">{titre[1]}</span>
      </h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

// La page « Mon Club Santé » (spec 033) : fiche, effectifs, équipe, élèves à confirmer, président.
export function EspaceClubSante({
  club,
  affiliations,
  onRafraichir,
}: {
  club: MonClubSante;
  affiliations: AffiliationsDuClub;
  onRafraichir: () => Promise<unknown>;
}) {
  const [aRefuser, setARefuser] = useState<AffiliationDuClub | null>(null);
  const [aRetirer, setARetirer] = useState<AffiliationDuClub | null>(null);
  const [desistement, setDesistement] = useState<MembreEquipe | null>(null);
  const [aPourvoir, setAPourvoir] = useState<Poste | "president" | null>(null);
  const [choix, setChoix] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const statut = STATUTS_CLUB[club.statut];
  const enService = club.statut === "actif" || club.statut === "en_regularisation";
  const president =
    club.president_prenom && club.president_nom
      ? `${club.president_prenom} ${club.president_nom}`
      : club.president_pseudonyme;
  const { etablissement } = club;

  const confirmer = async (affiliation: AffiliationDuClub) => {
    setErreur(null);
    try {
      await deciderAffiliation(affiliation.id, "confirmer", affiliation.version);
      await onRafraichir();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "La confirmation n'a pas abouti : réessaie.");
    }
  };

  const choisir = (poste: Poste | "president") => {
    setErreur(null);
    setChoix("");
    setAPourvoir(poste);
  };
  const liberer = async (poste: Poste) => {
    setErreur(null);
    try {
      await retirerPoste(poste);
      await onRafraichir();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Le retrait n'a pas abouti : réessaie.");
    }
  };
  const annulerRetrait = async (affiliation: AffiliationDuClub) => {
    setErreur(null);
    try {
      await annulerRetraitAffiliation(affiliation.id);
      await onRafraichir();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "L'annulation n'a pas abouti : réessaie.");
    }
  };
  // Un poste va à un élève qui n'en a pas ; la présidence, à tout autre membre.
  const candidats = affiliations.confirmees.filter(
    (a) => !a.president && (aPourvoir === "president" || !a.poste),
  );

  return (
    <div className="mt-6 space-y-6">
      <section className="rounded-3xl bg-white p-6 shadow-card ring-1 ring-border">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-lg font-extrabold text-ink">{club.nom}</p>
            <p className="mt-1 flex items-center gap-1.5 text-sm font-medium text-muted-foreground">
              <MapPin aria-hidden className="size-4" />
              {[etablissement.region, etablissement.dre, etablissement.iesg]
                .filter(Boolean)
                .join(" · ")}
            </p>
            {club.actif_le && (
              <p className="mt-1 text-sm font-semibold text-ink/70">
                Activé le {dateCourte(club.actif_le)}
              </p>
            )}
          </div>
          <span className={`rounded-full px-3 py-1 text-sm font-extrabold ${statut.classe}`}>
            {statut.libelle}
          </span>
        </div>
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <Jauge libelle="Encadrants" valeur={club.nb_encadreurs} seuil={club.seuils.encadreurs} />
          <Jauge libelle="Élèves confirmés" valeur={club.nb_eleves} seuil={club.seuils.eleves} />
        </div>
        <div className="mt-4">
          <MessageStatut club={club} />
        </div>
      </section>

      {erreur && (
        <p role="alert" className="rounded-2xl bg-logo-red/10 px-4 py-3 font-semibold text-ink">
          {erreur}
        </p>
      )}

      <Carte titre={["Élèves", "à confirmer"]}>
        <p className="text-sm font-medium text-muted-foreground">
          Confirme seulement les élèves que tu sais inscrits dans ton établissement : tu les vois
          par leur prénom et leur nom, avec leur classe et leur pseudonyme.
        </p>
        {affiliations.a_confirmer.length === 0 ? (
          <p className="mt-3 rounded-2xl bg-mist-soft px-4 py-3 font-medium text-muted-foreground">
            Aucun élève n'attend de confirmation.
          </p>
        ) : (
          <ul className="mt-3 divide-y">
            {affiliations.a_confirmer.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <span>
                  <span className="font-bold text-ink">{nomEleve(a)}</span>{" "}
                  <span className="text-sm font-medium text-muted-foreground">
                    · {libelleClasse(a.classe)} · pseudo {a.pseudonyme} · inscrit le{" "}
                    {dateCourte(a.demande_le)}
                  </span>
                </span>
                <span className="flex gap-2">
                  <Button
                    size="sm"
                    onClick={() => void confirmer(a)}
                    className="rounded-full font-bold"
                    aria-label={`Confirmer ${nomEleve(a)}`}
                  >
                    <Check className="size-4" /> Confirmer
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setARefuser(a)}
                    className="rounded-full font-bold"
                    aria-label={`Refuser ${nomEleve(a)}`}
                  >
                    <X className="size-4" /> Refuser
                  </Button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </Carte>

      {/* Spec 072 : le bureau compte 21 postes, il prend toute la largeur sous l'équipe. */}
      <div className="grid gap-6">
        <Carte titre={["Équipe", "d'encadrement"]}>
          <ul className="divide-y">
            {club.equipe.map((m) => (
              <li
                key={m.utilisateur_id}
                className="flex flex-wrap items-center justify-between gap-2 py-3"
              >
                <span>
                  <span className="font-bold text-ink">
                    {m.prenom} {m.nom}
                    {m.moi && " (toi)"}
                  </span>
                  <span className="block text-sm font-medium text-muted-foreground">
                    {libelleFonction(m.fonction)}
                    {m.signalement_en_attente && " · désistement signalé"}
                  </span>
                </span>
                {!m.moi && !m.signalement_en_attente && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setDesistement(m)}
                    className="rounded-full font-bold"
                  >
                    <UserX className="size-4" /> Signaler un départ
                  </Button>
                )}
              </li>
            ))}
          </ul>
          {club.mes_signalements.length > 0 && (
            <div className="mt-4">
              <p className="text-sm font-extrabold text-ink">Mes signalements</p>
              <ul className="mt-2 space-y-2 text-sm">
                {club.mes_signalements.map((s) => (
                  <li
                    key={s.id}
                    className="rounded-xl bg-mist-soft px-3 py-2 font-medium text-ink/80"
                  >
                    {s.encadreur_prenom} {s.encadreur_nom} · {dateCourte(s.signale_le)} ·{" "}
                    <strong>{LIBELLES_SIGNALEMENT[s.etat]}</strong>
                    {s.motif_decision && ` : ${s.motif_decision}`}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Carte>

        <Carte titre={["Le", "bureau"]}>
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-primary/5 p-3">
            <p className="flex items-center gap-2 font-bold text-ink">
              <Crown aria-hidden className="size-5 text-primary" />
              <span>
                <span className="block text-xs font-semibold text-muted-foreground">
                  {club.president_intitule}
                </span>
                {president ?? "Pas encore désigné"}
              </span>
            </p>
            {(enService || club.president_pseudonyme) && (
              <Button
                size="sm"
                onClick={() => choisir("president")}
                className="rounded-full font-bold"
              >
                {club.president_pseudonyme ? "Changer de président" : "Désigner un président"}
              </Button>
            )}
          </div>
          {!enService && !club.president_pseudonyme && (
            <p className="mt-2 text-sm font-medium text-muted-foreground">
              Tu pourras désigner un président dès que le club sera actif.
            </p>
          )}
          {GROUPES_DU_BUREAU.map((groupe) => (
            <section key={groupe.code} aria-label={groupe.nom} className="mt-4">
              <h4 className="text-sm font-extrabold uppercase tracking-wide text-logo-blue">
                {groupe.nom}
              </h4>
              {/* Deux colonnes : chaque titulaire à gauche, son adjoint à droite. */}
              <ul className="mt-1 grid gap-x-8 sm:grid-cols-2">
                {club.postes
                  .filter((p) => p.groupe === groupe.code)
                  .map(({ poste: code, intitule: libre }) => {
                    const titulaire = club.bureau.find((p) => p.poste === code);
                    const nom = titulaire?.intitule ?? libre;
                    return (
                      <li
                        key={code}
                        // Vice-président et conseiller seuls sur leur ligne ; chaque autre titulaire a son adjoint à côté.
                        className={`flex flex-wrap items-center justify-between gap-2 border-b border-border py-2.5 ${code === "vice_president" || code === "conseiller" ? "sm:col-span-2" : ""}`}
                      >
                        <span>
                          <span className="block text-xs font-semibold text-muted-foreground">
                            {nom}
                          </span>
                          <span
                            className={titulaire ? "font-bold text-ink" : "font-medium text-ink/60"}
                          >
                            {titulaire ? nomEleve(titulaire) : "Poste libre"}
                          </span>
                        </span>
                        <span className="flex gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => choisir(code)}
                            className="rounded-full font-bold"
                            aria-label={`${titulaire ? "Changer" : "Attribuer"} : ${libre}`}
                          >
                            {titulaire ? "Changer" : "Attribuer"}
                          </Button>
                          {titulaire && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => void liberer(code)}
                              className="rounded-full font-bold"
                              aria-label={`Retirer : ${libre}`}
                            >
                              <X className="size-4" />
                            </Button>
                          )}
                        </span>
                      </li>
                    );
                  })}
              </ul>
            </section>
          ))}
        </Carte>
      </div>

      <Carte titre={["Élèves", "confirmés"]}>
        {affiliations.confirmees.length === 0 ? (
          <p className="rounded-2xl bg-mist-soft px-4 py-3 font-medium text-muted-foreground">
            Aucun élève confirmé pour l'instant.
          </p>
        ) : (
          <ul className="divide-y">
            {affiliations.confirmees.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <span>
                  <span className="font-bold text-ink">{nomEleve(a)}</span>
                  {a.president && (
                    <span className="ml-2 rounded-full bg-primary/10 px-2 py-0.5 text-xs font-extrabold text-primary">
                      {a.intitule}
                    </span>
                  )}
                  {a.poste && (
                    <span className="ml-2 rounded-full bg-mist px-2 py-0.5 text-xs font-extrabold text-logo-blue">
                      {a.intitule}
                    </span>
                  )}
                  <span className="block text-sm font-medium text-muted-foreground">
                    {libelleClasse(a.classe)} · pseudo {a.pseudonyme}
                    {a.depuis && ` · confirmé le ${dateCourte(a.depuis)}`}
                  </span>
                  {a.retrait_demande && (
                    <span className="mt-1 inline-block rounded-full bg-sun/30 px-2 py-0.5 text-xs font-extrabold text-ink">
                      Retrait demandé : en attente de l'équipe
                    </span>
                  )}
                </span>
                <span className="flex flex-wrap gap-2">
                  {enService && <ReinitialiserMembre affiliationId={a.id} nom={nomEleve(a)} />}
                  {a.retrait_demande
                    ? a.retrait_par_moi && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void annulerRetrait(a)}
                          className="rounded-full font-bold"
                          aria-label={`Annuler le retrait de ${nomEleve(a)}`}
                        >
                          <Undo2 className="size-4" /> Annuler le retrait
                        </Button>
                      )
                    : !a.president && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setARetirer(a)}
                          className="rounded-full font-bold"
                          aria-label={`Retirer ${nomEleve(a)}`}
                        >
                          <UserMinus className="size-4" /> Retirer
                        </Button>
                      )}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Carte>

      <DialogueMotif
        ouvert={aRefuser !== null}
        onOuvert={(o) => !o && setARefuser(null)}
        titre={`Refuser ${aRefuser ? nomEleve(aRefuser) : ""} ?`}
        description="L'élève lira ton motif dans son espace."
        bouton="Refuser"
        danger
        onConfirme={async (motif) => {
          if (!aRefuser) return;
          await deciderAffiliation(aRefuser.id, "refuser", aRefuser.version, motif);
          setARefuser(null);
          await onRafraichir();
        }}
      />
      <DialogueMotif
        ouvert={aRetirer !== null}
        onOuvert={(o) => !o && setARetirer(null)}
        titre={`Retirer ${aRetirer ? nomEleve(aRetirer) : ""} du club ?`}
        description="L'équipe valide le retrait avant tout changement : d'ici là, l'élève reste membre et tu peux annuler ta demande. Une fois le retrait validé, il lira ton motif dans son espace."
        bouton="Retirer"
        danger
        onConfirme={async (motif) => {
          if (!aRetirer) return;
          await deciderAffiliation(aRetirer.id, "retirer", aRetirer.version, motif);
          setARetirer(null);
          await onRafraichir();
        }}
      />
      <DialogueMotif
        ouvert={desistement !== null}
        onOuvert={(o) => !o && setDesistement(null)}
        titre={`Signaler le départ de ${desistement?.prenom ?? ""} ${desistement?.nom ?? ""} ?`}
        description="L'équipe nationale vérifie ton signalement avant tout changement. Rien ne change tant qu'elle ne l'a pas confirmé."
        bouton="Signaler"
        onConfirme={async (motif) => {
          if (!desistement) return;
          await signalerDesistement(desistement.utilisateur_id, motif);
          setDesistement(null);
          await onRafraichir();
        }}
      />
      <DialogueFormulaire
        ouvert={aPourvoir !== null}
        onOuvert={(o) => !o && setAPourvoir(null)}
        titre={
          aPourvoir === "president"
            ? club.president_pseudonyme
              ? "Changer de président"
              : "Désigner un président"
            : (club.postes.find((p) => p.poste === aPourvoir)?.intitule ?? "")
        }
        description={
          aPourvoir !== "president"
            ? "Un élève a un seul poste. Le bureau n'est visible que dans l'espace du club."
            : club.president_pseudonyme
              ? `L'élève choisi gère aussitôt l'espace du club. ${president} redevient simple membre.`
              : "L'élève choisi gère aussitôt l'espace du club avec son compte."
        }
        bouton={aPourvoir === "president" ? "Désigner" : "Attribuer"}
        onEnvoie={async () => {
          if (!aPourvoir) return;
          if (!choix) throw new ErreurApi(422, "Choisis un élève confirmé.");
          if (aPourvoir === "president") await designerPresident(choix);
          else await attribuerPoste(aPourvoir, choix);
          await onRafraichir();
        }}
      >
        <Champ libelle="Élève choisi">
          <select value={choix} onChange={(e) => setChoix(e.target.value)} className={CHAMP_ADMIN}>
            <option value="">Choisis un élève</option>
            {candidats.map((a) => (
              <option key={a.id} value={a.id}>
                {nomEleve(a)} ({libelleClasse(a.classe)}, {a.pseudonyme})
              </option>
            ))}
          </select>
        </Champ>
      </DialogueFormulaire>
    </div>
  );
}
