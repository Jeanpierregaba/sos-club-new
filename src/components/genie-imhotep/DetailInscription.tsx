import { AlertTriangle, CheckCircle2, Undo2 } from "lucide-react";
import { useState, type ReactNode } from "react";

import { DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { DialogueMotif } from "@/components/admin/DialogueMotif";
import { Button } from "@/components/ui/button";
import {
  renvoyerInscriptionGenie,
  validerInscriptionGenie,
  type InscriptionGenieAdmin,
  type ParticipantGenie,
} from "@/lib/api/client";
import { dateHeure } from "@/lib/dates";
import { ETATS_INSCRIPTION, libelleClasse } from "@/lib/genie-imhotep";

// La fiche d'un club, lue par l'équipe (spec 068) : elle la valide, ou la renvoie au club avec un motif.
export function DetailInscription({
  inscription,
  decideur,
  close,
  onDecision,
}: {
  inscription: InscriptionGenieAdmin;
  decideur: boolean;
  // Édition close : plus aucune décision.
  close: boolean;
  onDecision: (apres: InscriptionGenieAdmin) => Promise<unknown> | void;
}) {
  const [validation, setValidation] = useState(false);
  const [renvoi, setRenvoi] = useState(false);
  const etat = ETATS_INSCRIPTION[inscription.etat];
  const i = inscription;

  return (
    <section
      aria-labelledby="fiche-club"
      className="space-y-6 rounded-3xl bg-white p-6 shadow-card ring-1 ring-border"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="fiche-club" className="text-2xl text-logo-blue">
            {i.club.nom}
          </h2>
          <p className="font-medium text-muted-foreground">
            {i.club.etablissement} · {i.commune ?? "commune non saisie"}
            {i.club.prefecture && ` · préfecture ${i.club.prefecture}`} · DRE {i.club.dre}
          </p>
        </div>
        <span className={`rounded-full px-3 py-1 text-xs font-extrabold ${etat.classe}`}>
          {etat.libelle}
        </span>
      </div>

      {i.signalements > 0 && (
        <p className="flex items-start gap-2 rounded-2xl bg-logo-red/10 p-4 text-sm font-bold text-logo-red">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
          {i.signalements === 1
            ? "Une personne de la fiche n'est plus membre du club ou n'y est plus rattachée."
            : `${i.signalements} personnes de la fiche ne sont plus membres du club ou n'y sont plus rattachées.`}
        </p>
      )}
      {i.motif && (
        <p className="rounded-2xl bg-sun/20 p-4 text-sm font-medium">
          <span className="font-bold">Renvoyée au club : </span>
          {i.motif}
        </p>
      )}

      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
        <Ligne terme="Chef d'établissement">
          {[i.chef_prenom, i.chef_nom].filter(Boolean).join(" ") || "—"}
        </Ligne>
        <Ligne terme="Contact du chef">
          {[i.chef_telephone, i.chef_email].filter(Boolean).join(" · ") || "—"}
        </Ligne>
        <Ligne terme="Envoyée le">{i.envoyee_le ? dateHeure(i.envoyee_le) : "—"}</Ligne>
        <Ligne terme="Attestation">
          {i.attestee_le ? `cochée le ${dateHeure(i.attestee_le)}` : "—"}
        </Ligne>
        {i.decide_le && <Ligne terme="Dernière décision">{dateHeure(i.decide_le)}</Ligne>}
      </dl>

      <Participants
        titre={`Bloc principal (A) — ${i.titulaires.length} / 6`}
        liste={i.titulaires}
      />
      <Participants
        titre={`Remplaçants (B) — ${i.remplacants.length}`}
        liste={i.remplacants}
        vide="Aucun remplaçant."
      />

      <div>
        <h3 className="text-lg text-logo-blue">Encadrants — {i.encadrants.length}</h3>
        <ul className="mt-2 grid gap-2 text-sm">
          {i.encadrants.map((e) => (
            <li key={e.encadreur_id} className="rounded-xl bg-mist/50 px-4 py-2 font-medium">
              {e.prenoms} {e.nom}
              {e.telephone && ` · ${e.telephone}`}
              {!e.rattache && (
                <span className="ml-2 font-bold text-logo-red">n'est plus rattaché au club</span>
              )}
            </li>
          ))}
        </ul>
      </div>

      {decideur && !close && (
        <div className="flex flex-wrap gap-2 border-t pt-5">
          {i.etat === "envoyee" && (
            <Button onClick={() => setValidation(true)}>
              <CheckCircle2 className="size-4" /> Valider l'inscription
            </Button>
          )}
          {(i.etat === "envoyee" || i.etat === "validee") && (
            <Button variant="outline" onClick={() => setRenvoi(true)}>
              <Undo2 className="size-4" /> Renvoyer au club
            </Button>
          )}
        </div>
      )}

      <DialogueFormulaire
        ouvert={validation}
        onOuvert={setValidation}
        titre="Valider l'inscription"
        description={`${i.club.nom} participe au championnat. Ses encadrants sont prévenus ; ils peuvent encore remplacer un élève tant que les inscriptions sont ouvertes.`}
        bouton="Valider"
        onEnvoie={async () => onDecision(await validerInscriptionGenie(i.id, i.version))}
      />
      <DialogueMotif
        ouvert={renvoi}
        onOuvert={setRenvoi}
        titre="Renvoyer l'inscription au club"
        description="Les encadrants du club reçoivent ton motif et peuvent corriger la fiche, même après la clôture des inscriptions."
        bouton="Renvoyer au club"
        longueurMin={5}
        onConfirme={async (motif) =>
          onDecision(await renvoyerInscriptionGenie(i.id, i.version, motif))
        }
      />
    </section>
  );
}

function Ligne({ terme, children }: { terme: string; children: ReactNode }) {
  return (
    <div>
      <dt className="font-bold text-muted-foreground">{terme}</dt>
      <dd className="font-medium">{children}</dd>
    </div>
  );
}

function Participants({
  titre,
  liste,
  vide,
}: {
  titre: string;
  liste: ParticipantGenie[];
  vide?: string;
}) {
  return (
    <div>
      <h3 className="text-lg text-logo-blue">{titre}</h3>
      {liste.length === 0 ? (
        <p className="mt-2 text-sm font-medium text-muted-foreground">{vide}</p>
      ) : (
        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th className="py-2 pr-3">Nom et prénoms</th>
                <th className="py-2 pr-3">Classe</th>
                <th className="py-2 pr-3">Pseudonyme</th>
                <th className="py-2">Contact</th>
              </tr>
            </thead>
            <tbody>
              {liste.map((p) => (
                <tr key={p.eleve_id} className="border-t">
                  <td className="py-2 pr-3 font-bold">
                    {p.nom} {p.prenoms}
                    {!p.membre && (
                      <span className="ml-2 font-bold text-logo-red">n'est plus membre</span>
                    )}
                  </td>
                  <td className="py-2 pr-3">{libelleClasse(p.classe)}</td>
                  <td className="py-2 pr-3">{p.pseudonyme ?? "—"}</td>
                  <td className="py-2">{p.contact ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
