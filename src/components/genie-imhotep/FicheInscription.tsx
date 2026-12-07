import { AlertTriangle, Loader2, Plus, Send, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  enregistrerGenieClub,
  envoyerGenieClub,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  type FicheGenieEntree,
  type ParticipantGenie,
  type VueGenieClub,
} from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";
import {
  ATTESTATION_GENIE,
  ETATS_INSCRIPTION,
  FICHE_GENIE,
  libelleClasse,
} from "@/lib/genie-imhotep";

const champCls =
  "mt-1 block h-12 w-full rounded-xl border bg-white px-4 font-medium outline-none transition focus:border-logo-blue disabled:bg-mist";

type Place = { eleve_id: string; contact: string };
type Saisie = {
  commune: string;
  chef_nom: string;
  chef_prenom: string;
  chef_telephone: string;
  chef_email: string;
  titulaires: Place[];
  remplacants: Place[];
  encadrants: string[];
};

const places = (liste: ParticipantGenie[]): Place[] =>
  liste.map((p) => ({ eleve_id: p.eleve_id, contact: p.contact ?? "" }));

function saisieDe(vue: VueGenieClub): Saisie {
  const f = vue.inscription;
  const titulaires = f ? places(f.titulaires) : [];
  return {
    commune: f?.commune ?? vue.club.localite ?? "",
    chef_nom: f?.chef_nom ?? "",
    chef_prenom: f?.chef_prenom ?? "",
    chef_telephone: f?.chef_telephone ?? "",
    chef_email: f?.chef_email ?? "",
    // Les 6 places du bloc A sont toujours montrées, vides au départ.
    titulaires: [
      ...titulaires,
      ...Array.from({ length: Math.max(0, FICHE_GENIE.titulaires - titulaires.length) }, () => ({
        eleve_id: "",
        contact: "",
      })),
    ],
    remplacants: f ? places(f.remplacants) : [],
    encadrants: f ? f.encadrants.map((e) => e.encadreur_id) : [],
  };
}

function entreeDe(saisie: Saisie, version: number | null): FicheGenieEntree {
  const choisis = (liste: Place[]) =>
    liste
      .filter((p) => p.eleve_id)
      .map((p) => ({ eleve_id: p.eleve_id, contact: p.contact.trim() || null }));
  return {
    version,
    commune: saisie.commune,
    chef_nom: saisie.chef_nom,
    chef_prenom: saisie.chef_prenom,
    chef_telephone: saisie.chef_telephone,
    chef_email: saisie.chef_email,
    titulaires: choisis(saisie.titulaires),
    remplacants: choisis(saisie.remplacants),
    encadrants: saisie.encadrants,
  };
}

// La fiche officielle d'inscription au Championnat national Génie Imhotep (spec 068), remplie par un encadrant du club.
export function FicheInscription({ initiale }: { initiale: VueGenieClub }) {
  const [vue, setVue] = useState(initiale);
  const [saisie, setSaisie] = useState<Saisie>(() => saisieDe(initiale));
  const [attestation, setAttestation] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [succes, setSucces] = useState<string | null>(null);
  const [enCours, setEnCours] = useState<"brouillon" | "envoi" | null>(null);

  const fiche = vue.inscription;
  const modifiable = vue.modifiable;
  const changer = <K extends keyof Saisie>(cle: K, valeur: Saisie[K]) =>
    setSaisie((avant) => ({ ...avant, [cle]: valeur }));

  // Les élèves de la fiche qui ont quitté le club restent choisis, signalés, jusqu'à leur remplacement.
  const anciens = [...(fiche?.titulaires ?? []), ...(fiche?.remplacants ?? [])].filter(
    (p) => !p.membre,
  );
  const choisis = new Set(
    [...saisie.titulaires, ...saisie.remplacants].map((p) => p.eleve_id).filter(Boolean),
  );
  const nbTitulaires = saisie.titulaires.filter((p) => p.eleve_id).length;

  async function agir(action: "brouillon" | "envoi") {
    setErreur(null);
    setSucces(null);
    setEnCours(action);
    try {
      let nouvelle = await enregistrerGenieClub(entreeDe(saisie, fiche?.version ?? null));
      if (action === "envoi" && nouvelle.inscription?.etat !== "envoyee") {
        nouvelle = await envoyerGenieClub(nouvelle.inscription!.version, attestation);
      }
      setVue(nouvelle);
      setSaisie(saisieDe(nouvelle));
      setSucces(
        action === "envoi"
          ? "Inscription envoyée : l'équipe va la vérifier. Tes collègues encadrants la voient aussi."
          : "Brouillon enregistré.",
      );
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(null);
    }
  }

  const choixEleve = (place: Place, onChange: (id: string) => void, etiquette: string) => (
    <select
      aria-label={etiquette}
      value={place.eleve_id}
      disabled={!modifiable}
      onChange={(e) => onChange(e.target.value)}
      className={champCls}
    >
      <option value="">Choisis un membre du club</option>
      {anciens
        .filter((a) => a.eleve_id === place.eleve_id)
        .map((a) => (
          <option key={a.eleve_id} value={a.eleve_id}>
            {a.prenoms} {a.nom} — n'est plus membre du club
          </option>
        ))}
      {vue.membres
        .filter((m) => m.eleve_id === place.eleve_id || !choisis.has(m.eleve_id))
        .map((m) => (
          <option key={m.eleve_id} value={m.eleve_id}>
            {m.nom} {m.prenoms} ({libelleClasse(m.classe)}, {m.pseudonyme})
          </option>
        ))}
    </select>
  );

  const ligne = (
    bloc: "titulaires" | "remplacants",
    place: Place,
    i: number,
    retirable: boolean,
  ) => {
    const maj = (changement: Partial<Place>) =>
      changer(
        bloc,
        saisie[bloc].map((p, j) => (j === i ? { ...p, ...changement } : p)),
      );
    const membre = vue.membres.find((m) => m.eleve_id === place.eleve_id);
    const ancien = anciens.find((a) => a.eleve_id === place.eleve_id);
    const libelle = `${bloc === "titulaires" ? "Titulaire" : "Remplaçant"} ${i + 1}`;
    return (
      <li key={i} className="grid gap-3 rounded-2xl bg-mist/50 p-4 sm:grid-cols-[2fr_1fr_auto]">
        <div>
          <span className="text-sm font-bold">
            {libelle}
            {membre && (
              <span className="ml-2 font-medium text-muted-foreground">
                Classe : {libelleClasse(membre.classe)}
              </span>
            )}
          </span>
          {choixEleve(place, (id) => maj({ eleve_id: id }), libelle)}
          {ancien && (
            <p className="mt-1 flex items-center gap-1 text-sm font-bold text-logo-red">
              <AlertTriangle aria-hidden className="size-4" /> N'est plus membre du club :
              remplace-le.
            </p>
          )}
        </div>
        <label className="block text-sm font-bold">
          Contact (facultatif)
          <input
            type="tel"
            inputMode="tel"
            maxLength={30}
            value={place.contact}
            disabled={!modifiable || !place.eleve_id}
            onChange={(e) => maj({ contact: e.target.value })}
            className={champCls}
          />
        </label>
        {retirable && modifiable ? (
          <Button
            type="button"
            variant="ghost"
            className="self-end"
            aria-label={`Retirer le ${libelle.toLowerCase()}`}
            onClick={() =>
              changer(
                bloc,
                saisie[bloc].filter((_, j) => j !== i),
              )
            }
          >
            <Trash2 aria-hidden className="size-4" />
          </Button>
        ) : (
          <span />
        )}
      </li>
    );
  };

  return (
    <div className="mt-8 space-y-6">
      {vue.edition && (
        <section className="rounded-[1.75rem] bg-white p-5 shadow-card md:p-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-2xl text-logo-blue">
              {vue.edition.numero}e édition — {vue.edition.annee_scolaire.replace("-", " – ")}
            </h2>
            {fiche && (
              <span
                className={`rounded-full px-3 py-1 text-sm font-bold ${ETATS_INSCRIPTION[fiche.etat].classe}`}
              >
                {ETATS_INSCRIPTION[fiche.etat].libelle}
              </span>
            )}
          </div>
          <p className="mt-2 font-medium text-ink/80">
            {vue.edition.inscriptions_du && vue.edition.inscriptions_au
              ? `Inscriptions du ${dateCourte(vue.edition.inscriptions_du)} au ${dateCourte(vue.edition.inscriptions_au)}.`
              : "Les dates des inscriptions ne sont pas encore fixées."}
            {vue.edition.coup_envoi && ` Coup d'envoi le ${dateCourte(vue.edition.coup_envoi)}.`}
          </p>
          {fiche?.envoyee_le && (
            <p className="mt-1 text-sm font-medium text-muted-foreground">
              Envoyée le {dateCourte(fiche.envoyee_le)}
              {fiche.envoyee_par && ` par ${fiche.envoyee_par}`}.
            </p>
          )}
          {fiche?.etat === "a_corriger" && fiche.motif && (
            <Alert className="mt-4 border-logo-red/30">
              <AlertDescription>
                <strong>L'équipe te demande une correction :</strong> {fiche.motif}
              </AlertDescription>
            </Alert>
          )}
          {!modifiable && (
            <p className="mt-4 rounded-2xl bg-mist p-4 font-semibold text-ink/80">
              {fiche
                ? "Les inscriptions sont closes : la fiche de ton club ne peut plus changer."
                : "Les inscriptions ne sont pas ouvertes : la fiche se remplira ici à leur ouverture."}
            </p>
          )}
        </section>
      )}

      {(modifiable || fiche) && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void agir("envoi");
          }}
          className="space-y-6"
        >
          <Bloc titre="Établissement">
            <dl className="grid gap-3 sm:grid-cols-2">
              <Info libelle="Nom" valeur={vue.club.etablissement} />
              <Info libelle="Préfecture" valeur={vue.club.prefecture ?? "—"} />
            </dl>
            <label className="mt-3 block text-sm font-bold">
              Commune
              <input
                maxLength={100}
                value={saisie.commune}
                disabled={!modifiable}
                onChange={(e) => changer("commune", e.target.value)}
                className={champCls}
              />
            </label>
          </Bloc>

          <Bloc titre="Chef d'établissement">
            <div className="grid gap-3 sm:grid-cols-2">
              {(
                [
                  ["chef_nom", "Nom", "text"],
                  ["chef_prenom", "Prénom", "text"],
                  ["chef_telephone", "Contact", "tel"],
                  ["chef_email", "E-mail (facultatif)", "email"],
                ] as const
              ).map(([cle, libelle, type]) => (
                <label key={cle} className="block text-sm font-bold">
                  {libelle}
                  <input
                    type={type}
                    maxLength={cle === "chef_email" ? 254 : 100}
                    value={saisie[cle]}
                    disabled={!modifiable}
                    onChange={(e) => changer(cle, e.target.value)}
                    className={champCls}
                  />
                </label>
              ))}
            </div>
          </Bloc>

          <Bloc
            titre={`Bloc principal (A) — ${nbTitulaires} / ${FICHE_GENIE.titulaires} titulaires`}
            aide="Six élèves membres du club. Nom, prénoms et classe viennent de leur compte."
          >
            {vue.membres.length < FICHE_GENIE.titulaires && (
              <p className="mb-3 font-semibold text-logo-red">
                Ton club compte {vue.membres.length} membre{vue.membres.length > 1 ? "s" : ""} : il
                faut 6 titulaires membres du club pour envoyer l'inscription.
              </p>
            )}
            <ol className="grid gap-3">
              {saisie.titulaires.map((p, i) => ligne("titulaires", p, i, false))}
            </ol>
          </Bloc>

          <Bloc
            titre={`Bloc des remplaçants (B) — ${saisie.remplacants.length} / ${FICHE_GENIE.remplacants}`}
            aide="De 0 à 6 élèves, choisis de la même façon."
          >
            <ol className="grid gap-3">
              {saisie.remplacants.map((p, i) => ligne("remplacants", p, i, true))}
            </ol>
            {modifiable && saisie.remplacants.length < FICHE_GENIE.remplacants && (
              <Button
                type="button"
                variant="outline"
                className="mt-3"
                onClick={() =>
                  changer("remplacants", [...saisie.remplacants, { eleve_id: "", contact: "" }])
                }
              >
                <Plus aria-hidden className="size-4" /> Ajouter un remplaçant
              </Button>
            )}
          </Bloc>

          <Bloc
            titre={`Encadrants — ${saisie.encadrants.length} / ${FICHE_GENIE.encadrants}`}
            aide="De 1 à 3 encadrants rattachés au club, avec le téléphone de leur compte."
          >
            <ul className="grid gap-2">
              {[
                ...vue.encadrants,
                // Un encadrant de la fiche qui a quitté le club reste visible, signalé.
                ...(fiche?.encadrants ?? [])
                  .filter((e) => !e.rattache)
                  .map((e) => ({ ...e, parti: true })),
              ].map((e) => {
                const coche = saisie.encadrants.includes(e.encadreur_id);
                const parti = "parti" in e;
                return (
                  <li key={e.encadreur_id}>
                    <label className="flex items-center gap-3 rounded-2xl bg-mist/50 p-3 font-semibold">
                      <input
                        type="checkbox"
                        className="size-4"
                        checked={coche}
                        disabled={
                          !modifiable ||
                          (!coche && (parti || saisie.encadrants.length >= FICHE_GENIE.encadrants))
                        }
                        onChange={() =>
                          changer(
                            "encadrants",
                            coche
                              ? saisie.encadrants.filter((x) => x !== e.encadreur_id)
                              : [...saisie.encadrants, e.encadreur_id],
                          )
                        }
                      />
                      <span>
                        {e.prenoms} {e.nom}
                        <span className="ml-2 font-medium text-muted-foreground">
                          {e.telephone ?? "Pas de téléphone sur son compte"}
                        </span>
                        {parti && (
                          <span className="ml-2 font-bold text-logo-red">
                            N'est plus rattaché au club
                          </span>
                        )}
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
          </Bloc>

          {modifiable && (
            <section className="space-y-4 rounded-[1.75rem] bg-white p-5 shadow-card md:p-8">
              {fiche?.etat !== "envoyee" && fiche?.etat !== "validee" && (
                <label className="flex gap-3 font-semibold">
                  <input
                    type="checkbox"
                    className="mt-1 size-4 shrink-0"
                    checked={attestation}
                    onChange={(e) => setAttestation(e.target.checked)}
                  />
                  {ATTESTATION_GENIE}
                </label>
              )}
              {(fiche?.etat === "envoyee" || fiche?.etat === "validee") && (
                <p className="font-medium text-ink/80">
                  Une modification renvoie l'inscription en validation auprès de l'équipe.
                </p>
              )}
              {erreur && (
                <Alert variant="destructive">
                  <AlertDescription>{erreur}</AlertDescription>
                </Alert>
              )}
              {succes && (
                <p role="status" className="font-bold text-primary">
                  {succes}
                </p>
              )}
              <div className="flex flex-wrap gap-3">
                {(!fiche || fiche.etat === "brouillon" || fiche.etat === "a_corriger") && (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={enCours !== null}
                    onClick={() => void agir("brouillon")}
                  >
                    {enCours === "brouillon" && <Loader2 className="size-4 animate-spin" />}
                    Enregistrer le brouillon
                  </Button>
                )}
                <Button type="submit" disabled={enCours !== null}>
                  {enCours === "envoi" ? (
                    <Loader2 className="size-4 animate-spin" />
                  ) : (
                    <Send aria-hidden className="size-4" />
                  )}
                  {fiche?.etat === "envoyee" || fiche?.etat === "validee"
                    ? "Enregistrer les modifications"
                    : "Envoyer l'inscription"}
                </Button>
              </div>
            </section>
          )}
        </form>
      )}
    </div>
  );
}

function Bloc({ titre, aide, children }: { titre: string; aide?: string; children: ReactNode }) {
  return (
    <fieldset className="rounded-[1.75rem] bg-white p-5 shadow-card md:p-8">
      <legend className="sr-only">{titre}</legend>
      <h3 aria-hidden className="text-xl text-logo-blue">
        {titre}
      </h3>
      {aide && <p className="mb-3 text-sm font-medium text-muted-foreground">{aide}</p>}
      {children}
    </fieldset>
  );
}

function Info({ libelle, valeur }: { libelle: string; valeur: string }) {
  return (
    <div>
      <dt className="text-sm font-bold text-muted-foreground">{libelle}</dt>
      <dd className="font-semibold">{valeur}</dd>
    </div>
  );
}
