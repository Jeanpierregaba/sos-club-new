import { Award, Plus } from "lucide-react";
import { useState } from "react";

import { Champ, CHAMP_ADMIN, DialogueFormulaire } from "@/components/admin/DialogueFormulaire";
import { Button } from "@/components/ui/button";
import {
  primerJoueurGenie,
  retirerPrimeGenie,
  type PrimeGenieAdmin,
  type PrimesGenieAdmin,
} from "@/lib/api/client";

type Saisie = { eleve_id: string; distinction: string; rang: string };

// Les joueurs primés d'une édition (spec 068), choisis par l'équipe nationale parmi les élèves des clubs validés.
// Le public ne voit que leur pseudonyme et leur établissement.
export function PrimesEdition({
  editionId,
  primes,
  organisateur,
  close,
  onChange,
}: {
  editionId: string;
  primes: PrimesGenieAdmin;
  // « Génie Imhotep : modifier », au niveau national.
  organisateur: boolean;
  close: boolean;
  onChange: () => unknown;
}) {
  const [saisie, setSaisie] = useState<Saisie | null>(null);
  const [retiree, setRetiree] = useState<PrimeGenieAdmin | null>(null);
  const actif = organisateur && !close;

  return (
    <section aria-label="Joueurs primés" className="space-y-4">
      {actif && (
        <Button
          onClick={() =>
            setSaisie({ eleve_id: "", distinction: "", rang: String(primes.primes.length + 1) })
          }
          disabled={primes.candidats.length === 0}
        >
          <Plus className="size-4" /> Primer un joueur
        </Button>
      )}
      {primes.primes.length === 0 ? (
        <p className="rounded-3xl bg-white p-6 font-medium text-muted-foreground ring-1 ring-border">
          Aucun joueur primé pour l'instant.
        </p>
      ) : (
        <ul className="grid gap-3">
          {primes.primes.map((p) => (
            <li
              key={p.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white p-4 ring-1 ring-border"
            >
              <div className="flex items-start gap-3">
                <Award className="mt-0.5 size-5 shrink-0 text-sun" aria-hidden />
                <div>
                  <p className="font-bold">
                    {p.rang}. {p.distinction}
                  </p>
                  <p className="text-sm font-medium text-muted-foreground">
                    {p.pseudonyme} ({p.nom}) · {p.club}
                  </p>
                </div>
              </div>
              {actif && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-logo-red"
                  onClick={() => setRetiree(p)}
                >
                  Retirer
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}

      <DialogueFormulaire
        ouvert={saisie !== null}
        onOuvert={(o) => !o && setSaisie(null)}
        titre="Primer un joueur"
        description="Le public verra son pseudonyme et son établissement, jamais son nom."
        bouton="Primer"
        onEnvoie={async () => {
          await primerJoueurGenie(editionId, {
            eleve_id: saisie!.eleve_id,
            distinction: saisie!.distinction.trim(),
            rang: Number(saisie!.rang),
          });
          await onChange();
        }}
      >
        {saisie && (
          <div className="grid gap-4">
            <Champ libelle="Joueur">
              <select
                value={saisie.eleve_id}
                onChange={(e) => setSaisie({ ...saisie, eleve_id: e.target.value })}
                className={CHAMP_ADMIN}
                required
              >
                <option value="">Choisis un joueur inscrit</option>
                {primes.candidats.map((c) => (
                  <option key={c.eleve_id} value={c.eleve_id}>
                    {c.pseudonyme} ({c.nom}) — {c.club}
                  </option>
                ))}
              </select>
            </Champ>
            <Champ libelle="Distinction">
              <input
                value={saisie.distinction}
                onChange={(e) => setSaisie({ ...saisie, distinction: e.target.value })}
                minLength={3}
                maxLength={120}
                placeholder="Meilleur joueur de la finale"
                className={CHAMP_ADMIN}
                required
              />
            </Champ>
            <Champ libelle="Ordre d'affichage">
              <input
                type="number"
                min={1}
                max={20}
                value={saisie.rang}
                onChange={(e) => setSaisie({ ...saisie, rang: e.target.value })}
                className={CHAMP_ADMIN}
                required
              />
            </Champ>
          </div>
        )}
      </DialogueFormulaire>

      <DialogueFormulaire
        ouvert={retiree !== null}
        onOuvert={(o) => !o && setRetiree(null)}
        titre="Retirer cette distinction ?"
        description={retiree ? `${retiree.distinction} : ${retiree.pseudonyme}.` : ""}
        bouton="Retirer"
        danger
        onEnvoie={async () => {
          await retirerPrimeGenie(retiree!.id);
          await onChange();
        }}
      />
    </section>
  );
}
