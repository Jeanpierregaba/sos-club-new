import { Pencil, Plus, Trash2, Trophy } from "lucide-react";
import { useState } from "react";

import { Champ, CHAMP_ADMIN, DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { FormRencontre } from "@/components/genie-imhotep/FormRencontre";
import { Button } from "@/components/ui/button";
import {
  corrigerRencontreGenie,
  qualifierClubGenie,
  retirerQualificationGenie,
  saisirRencontreGenie,
  supprimerRencontreGenie,
  type EtapeGenie,
  type QualificationGenieAdmin,
  type RencontreGenieAdmin,
  type ResultatsGenieAdmin,
} from "@/lib/api/client";
import { dateCourte } from "@/lib/dates";
import {
  egalite,
  etapePrecedente,
  ETAPES_GENIE,
  LIBELLES_ETAPE,
  NATIONALES_GENIE,
  rencontreVide,
  type SaisieRencontre,
} from "@/lib/genie-imhotep";

type Retrait =
  | { type: "rencontre"; rencontre: RencontreGenieAdmin }
  | { type: "qualification"; qualification: QualificationGenieAdmin };

const nombre = (valeur: string) => Number(valeur);

// Les résultats d'une édition (spec 068), étape par étape. Une DRE saisit les 4 premières phases entre ses clubs ;
// l'équipe nationale, la phase nationale. L'API vérifie chaque règle : la page n'en propose que les choix possibles.
export function RencontresEdition({
  editionId,
  resultats,
  saisisseur,
  national,
  close,
  onChange,
}: {
  editionId: string;
  resultats: ResultatsGenieAdmin;
  // « Génie Imhotep : modifier » : saisir et corriger.
  saisisseur: boolean;
  // Au niveau national : la phase nationale en plus.
  national: boolean;
  close: boolean;
  onChange: () => unknown;
}) {
  const [nouvelle, setNouvelle] = useState<SaisieRencontre | null>(null);
  const [corrigee, setCorrigee] = useState<{
    rencontre: RencontreGenieAdmin;
    saisie: SaisieRencontre;
  } | null>(null);
  const [qualif, setQualif] = useState<{
    etape: EtapeGenie;
    club_id: string;
    motif: string;
  } | null>(null);
  const [retrait, setRetrait] = useState<Retrait | null>(null);

  const actif = saisisseur && !close;
  const touche = (etape: EtapeGenie) => actif && (national || !NATIONALES_GENIE.has(etape));
  const etapes = ETAPES_GENIE.filter(
    (e) =>
      resultats.rencontres.some((r) => r.etape === e) ||
      resultats.qualifications.some((q) => q.etape === e),
  );
  // Se qualifier pour la demi-finale ou la finale, c'est passer une étape nationale.
  const etapesQualif = ETAPES_GENIE.filter((e) => {
    const avant = etapePrecedente(e);
    return avant !== null && (national || !NATIONALES_GENIE.has(avant));
  });
  const premiere = resultats.clubs.find((c) => c.a_jouer)?.a_jouer ?? "prefectorale";

  return (
    <section aria-label="Rencontres" className="space-y-6">
      {actif && (
        <div className="flex flex-wrap gap-2">
          <Button
            onClick={() =>
              setNouvelle(
                rencontreVide(
                  national || !NATIONALES_GENIE.has(premiere) ? premiere : "prefectorale",
                ),
              )
            }
          >
            <Plus className="size-4" /> Saisir une rencontre
          </Button>
          <Button
            variant="outline"
            onClick={() => setQualif({ etape: "communale", club_id: "", motif: "" })}
          >
            Qualifier sans rencontre
          </Button>
        </div>
      )}

      {etapes.length === 0 ? (
        <p className="rounded-3xl bg-white p-6 font-medium text-muted-foreground ring-1 ring-border">
          Aucune rencontre saisie pour l'instant.
        </p>
      ) : (
        etapes.map((etape) => (
          <section key={etape} aria-label={LIBELLES_ETAPE[etape]} className="space-y-3">
            <h3 className="text-xl text-logo-blue">{LIBELLES_ETAPE[etape]}</h3>
            <ul className="grid gap-3">
              {resultats.rencontres
                .filter((r) => r.etape === etape)
                .map((r) => (
                  <li
                    key={r.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white p-4 ring-1 ring-border"
                  >
                    <div className="min-w-0">
                      <p className="flex flex-wrap items-center gap-x-2 font-semibold">
                        <span
                          className={
                            r.gagnant_id === r.club_a.id ? "font-extrabold text-primary" : ""
                          }
                        >
                          {r.club_a.nom}
                        </span>
                        <span className="tabular-nums">
                          {r.points_a} – {r.points_b}
                        </span>
                        <span
                          className={
                            r.gagnant_id === r.club_b.id ? "font-extrabold text-primary" : ""
                          }
                        >
                          {r.club_b.nom}
                        </span>
                        {etape === "finale" && (
                          <Trophy className="size-4 text-sun" aria-label="Finale" />
                        )}
                      </p>
                      <p className="text-sm font-medium text-muted-foreground">
                        {[
                          r.groupe,
                          r.joue_le && `le ${dateCourte(r.joue_le)}`,
                          // Une rencontre nationale oppose deux DRE : on n'en affiche aucune.
                          r.dre_code && `DRE ${r.club_a.dre}`,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </p>
                    </div>
                    {touche(etape) && (
                      <div className="flex gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() =>
                            setCorrigee({
                              rencontre: r,
                              saisie: {
                                etape: r.etape,
                                groupe: r.groupe ?? "",
                                joue_le: r.joue_le ?? "",
                                club_a_id: r.club_a.id,
                                club_b_id: r.club_b.id,
                                points_a: String(r.points_a),
                                points_b: String(r.points_b),
                                gagnant_id: r.gagnant_id,
                              },
                            })
                          }
                        >
                          <Pencil className="size-4" /> Corriger
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          className="text-logo-red"
                          onClick={() => setRetrait({ type: "rencontre", rencontre: r })}
                        >
                          <Trash2 className="size-4" /> Supprimer
                        </Button>
                      </div>
                    )}
                  </li>
                ))}
              {resultats.qualifications
                .filter((q) => q.etape === etape)
                .map((q) => (
                  <li
                    key={q.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-dashed p-4"
                  >
                    <p className="text-sm font-medium">
                      <span className="font-bold">{q.club.nom}</span> qualifié sans rencontre :{" "}
                      {q.motif}
                    </p>
                    {touche(etapePrecedente(etape) ?? etape) && (
                      <Button
                        variant="ghost"
                        size="sm"
                        className="text-logo-red"
                        onClick={() => setRetrait({ type: "qualification", qualification: q })}
                      >
                        Retirer
                      </Button>
                    )}
                  </li>
                ))}
            </ul>
          </section>
        ))
      )}

      <section aria-label="Clubs validés" className="space-y-3">
        <h3 className="text-xl text-logo-blue">Clubs validés</h3>
        {resultats.clubs.length === 0 ? (
          <p className="font-medium text-muted-foreground">Aucune inscription validée.</p>
        ) : (
          <ul className="grid gap-2 sm:grid-cols-2">
            {resultats.clubs.map((c) => (
              <li key={c.id} className="rounded-2xl bg-white p-3 text-sm ring-1 ring-border">
                <span className="font-bold">{c.nom}</span>
                <span className="block font-medium text-muted-foreground">
                  DRE {c.dre} ·{" "}
                  {c.a_jouer
                    ? `à jouer : ${LIBELLES_ETAPE[c.a_jouer].toLowerCase()}`
                    : "éliminé ou champion"}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <DialogueFormulaire
        ouvert={nouvelle !== null}
        onOuvert={(o) => !o && setNouvelle(null)}
        titre="Saisir une rencontre"
        description="Le club qui a le plus de points gagne et se qualifie pour l'étape suivante."
        bouton="Enregistrer la rencontre"
        onEnvoie={async () => {
          const s = nouvelle!;
          await saisirRencontreGenie(editionId, {
            etape: s.etape,
            groupe: s.groupe || null,
            joue_le: s.joue_le || null,
            club_a_id: s.club_a_id,
            club_b_id: s.club_b_id,
            points_a: nombre(s.points_a),
            points_b: nombre(s.points_b),
            gagnant_id: egalite(s.points_a, s.points_b) ? s.gagnant_id || null : null,
          });
          await onChange();
        }}
      >
        {nouvelle && (
          <FormRencontre
            saisie={nouvelle}
            onSaisie={setNouvelle}
            clubs={resultats.clubs}
            national={national}
          />
        )}
      </DialogueFormulaire>

      <DialogueFormulaire
        ouvert={corrigee !== null}
        onOuvert={(o) => !o && setCorrigee(null)}
        titre={
          corrigee ? `Corriger : ${LIBELLES_ETAPE[corrigee.rencontre.etape].toLowerCase()}` : ""
        }
        description="Si le gagnant change, ses rencontres de l'étape suivante doivent d'abord être retirées."
        bouton="Enregistrer"
        onEnvoie={async () => {
          const { rencontre, saisie: s } = corrigee!;
          await corrigerRencontreGenie(rencontre.id, {
            version: rencontre.version,
            points_a: nombre(s.points_a),
            points_b: nombre(s.points_b),
            gagnant_id: egalite(s.points_a, s.points_b) ? s.gagnant_id || null : null,
            groupe: s.groupe || null,
            joue_le: s.joue_le || null,
          });
          await onChange();
        }}
      >
        {corrigee && (
          <FormRencontre
            saisie={corrigee.saisie}
            onSaisie={(saisie) => setCorrigee({ ...corrigee, saisie })}
            clubs={resultats.clubs}
            national={national}
            correction
            noms={[corrigee.rencontre.club_a.nom, corrigee.rencontre.club_b.nom]}
          />
        )}
      </DialogueFormulaire>

      <DialogueFormulaire
        ouvert={qualif !== null}
        onOuvert={(o) => !o && setQualif(null)}
        titre="Qualifier sans rencontre"
        description="Seul de son groupe, forfait de l'adversaire : le club passe l'étape précédente sans la jouer."
        bouton="Qualifier"
        onEnvoie={async () => {
          await qualifierClubGenie(editionId, qualif!);
          await onChange();
        }}
      >
        {qualif && (
          <div className="grid gap-4">
            <Champ libelle="Qualifié pour">
              <select
                value={qualif.etape}
                onChange={(e) =>
                  setQualif({ ...qualif, etape: e.target.value as EtapeGenie, club_id: "" })
                }
                className={CHAMP_ADMIN}
              >
                {etapesQualif.map((e) => (
                  <option key={e} value={e}>
                    {LIBELLES_ETAPE[e]}
                  </option>
                ))}
              </select>
            </Champ>
            <Champ libelle="Club">
              <select
                value={qualif.club_id}
                onChange={(e) => setQualif({ ...qualif, club_id: e.target.value })}
                className={CHAMP_ADMIN}
                required
              >
                <option value="">Choisis un club</option>
                {resultats.clubs
                  .filter((c) => c.a_jouer === etapePrecedente(qualif.etape))
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.nom} — {c.etablissement}
                    </option>
                  ))}
              </select>
            </Champ>
            <Champ libelle="Motif">
              <input
                value={qualif.motif}
                onChange={(e) => setQualif({ ...qualif, motif: e.target.value })}
                minLength={5}
                maxLength={300}
                placeholder="Seul club de son groupe."
                className={CHAMP_ADMIN}
                required
              />
            </Champ>
          </div>
        )}
      </DialogueFormulaire>

      <DialogueFormulaire
        ouvert={retrait !== null}
        onOuvert={(o) => !o && setRetrait(null)}
        titre={
          retrait?.type === "rencontre" ? "Supprimer la rencontre ?" : "Retirer la qualification ?"
        }
        description={
          retrait?.type === "rencontre" && retrait.rencontre.etape === "finale"
            ? "L'édition n'aura plus de champion : ses 200 points lui seront retirés."
            : "Ses résultats suivants doivent d'abord être retirés."
        }
        bouton={retrait?.type === "rencontre" ? "Supprimer" : "Retirer"}
        danger
        onEnvoie={async () => {
          if (retrait!.type === "rencontre")
            await supprimerRencontreGenie(retrait!.rencontre.id, retrait!.rencontre.version);
          else await retirerQualificationGenie(retrait!.qualification.id);
          await onChange();
        }}
      />
    </section>
  );
}
