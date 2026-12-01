import { Loader2, RotateCcw } from "lucide-react";
import { useState } from "react";

import { EcartDroits } from "@/components/admin/collaborateurs/EcartDroits";
import type { Agir } from "@/components/admin/collaborateurs/OngletCompte";
import { Champ, CHAMP_ADMIN } from "@/components/admin/DialogueFormulaire";
import { MatriceDroits } from "@/components/admin/MatriceDroits";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cleDroit, depuisCles, memesDroits } from "@/lib/admin";
import { modifierDroits, type Catalogue, type CollaborateurDetail } from "@/lib/api/client";

// Spec 059 : le rôle, les droits, le périmètre et la fin d'accès d'un collaborateur. Il suit son rôle tant que sa grille
// est celle du rôle ; sinon il est « sur mesure ».
export function OngletRole({
  c,
  catalogue,
  moiMeme,
  agir,
  enCours,
}: {
  c: CollaborateurDetail;
  catalogue: Catalogue;
  moiMeme: boolean;
  agir: Agir;
  enCours: boolean;
}) {
  const [roleId, setRoleId] = useState(c.role_id ?? "");
  const [droits, setDroits] = useState(new Set(c.droits.map(cleDroit)));
  const [perimetre, setPerimetre] = useState(c.perimetre_dre ?? "");
  const [fin, setFin] = useState(c.fin_acces?.slice(0, 10) ?? "");
  const [motif, setMotif] = useState("");
  const fige = moiMeme || c.statut === "revoque";
  const role = catalogue.roles.find((r) => r.id === roleId);
  const duRole = new Set(role?.droits.map(cleDroit));
  const suit = role !== undefined && memesDroits(droits, duRole);

  if (c.super_admin) {
    return (
      <section className="rounded-3xl bg-white p-6 font-medium shadow-sm ring-1 ring-border md:p-8">
        Un super-administrateur a tous les droits, sur tout le territoire. Pour lui donner un rôle,
        retire-lui d'abord ce statut depuis « Sécurité ».
      </section>
    );
  }

  return (
    <section className="space-y-4 rounded-3xl bg-white p-6 shadow-sm ring-1 ring-border md:p-8">
      <h2 className="text-xl text-logo-blue">Rôle et permissions</h2>
      <div className="grid gap-4 sm:grid-cols-3">
        <Champ libelle="Rôle">
          <select
            value={roleId}
            disabled={fige}
            onChange={(e) => {
              const choisi = catalogue.roles.find((r) => r.id === e.target.value);
              setRoleId(e.target.value);
              if (choisi) setDroits(new Set(choisi.droits.map(cleDroit)));
            }}
            className={CHAMP_ADMIN}
          >
            <option value="">Aucun (droits sur mesure)</option>
            {catalogue.roles
              .filter((r) => r.actif || r.id === c.role_id)
              .map((r) => (
                <option key={r.id} value={r.id}>
                  {r.libelle}
                  {!r.actif && " (désactivé)"}
                </option>
              ))}
          </select>
        </Champ>
        <Champ libelle="Périmètre">
          <select
            value={perimetre}
            disabled={fige}
            onChange={(e) => setPerimetre(e.target.value)}
            className={CHAMP_ADMIN}
          >
            <option value="">National</option>
            {/* Les DRE actives, plus le périmètre actuel même s'il a été désactivé depuis. */}
            {Object.entries(catalogue.dre)
              .filter(([id]) => catalogue.dre_actives.includes(id) || id === perimetre)
              .map(([id, libelle]) => (
                <option key={id} value={id}>
                  DRE {libelle}
                </option>
              ))}
          </select>
        </Champ>
        <Champ libelle="Fin d'accès (facultatif)">
          <input
            type="date"
            value={fin}
            disabled={fige}
            onChange={(e) => setFin(e.target.value)}
            className={CHAMP_ADMIN}
          />
        </Champ>
      </div>

      {role && (
        <div role="status" className="rounded-2xl bg-mist-soft p-4 text-sm font-semibold">
          {suit ? (
            <p>
              Suit le rôle « {role.libelle} » : ses droits changent avec lui. Ajuste une case pour
              passer sur mesure.
            </p>
          ) : (
            <>
              <p>
                Sur mesure, à partir du rôle « {role.libelle} » : les changements de ce rôle ne
                touchent pas cette personne.
              </p>
              <EcartDroits
                catalogue={catalogue}
                ajoutes={depuisCles([...droits].filter((d) => !duRole.has(d)))}
                retires={depuisCles([...duRole].filter((d) => !droits.has(d)))}
              />
              {!fige && (
                <Button
                  type="button"
                  variant="outline"
                  className="mt-3 rounded-full font-bold"
                  onClick={() => setDroits(new Set(duRole))}
                >
                  <RotateCcw className="size-4" /> Réaligner sur le rôle
                </Button>
              )}
            </>
          )}
        </div>
      )}

      <MatriceDroits
        catalogue={catalogue}
        valeur={droits}
        onChange={setDroits}
        lectureSeule={fige}
      />
      {!fige && (
        <div className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
          <Champ libelle="Motif de la modification (inscrit au journal)">
            <Textarea
              value={motif}
              onChange={(e) => setMotif(e.target.value)}
              maxLength={500}
              rows={2}
              className="font-medium"
            />
          </Champ>
          <Button
            onClick={() =>
              agir(
                () =>
                  modifierDroits(c.id, {
                    version: c.version,
                    role_id: roleId || null,
                    role_version: role?.version ?? null,
                    droits: depuisCles(droits),
                    perimetre_dre: perimetre || null,
                    fin_acces: fin ? `${fin}T23:59:59Z` : null,
                    motif: motif.trim(),
                  }),
                "Rôle et permissions enregistrés, et inscrits au journal.",
              )
            }
            disabled={enCours || motif.trim().length < 3}
            className="btn-fx h-11 rounded-full px-6 font-bold"
          >
            {enCours && <Loader2 className="size-4 animate-spin" />}
            Enregistrer
          </Button>
        </div>
      )}
    </section>
  );
}
