import { ArrowDownWideNarrow, ArrowUpNarrowWide } from "lucide-react";
import { useEffect, useId, useState } from "react";

import { Choix } from "@/components/admin/filtres/Choix";
import { ChoixEtablissement } from "@/components/admin/filtres/ChoixEtablissement";
import { CHAMP } from "@/components/admin/filtres/champ";
import { ChoixMultiple } from "@/components/admin/filtres/ChoixMultiple";
import { PanneauFiltres } from "@/components/admin/filtres/PanneauFiltres";
import { type Pastille, Pastilles } from "@/components/admin/filtres/Pastilles";
import { Periode } from "@/components/admin/filtres/Periode";
import { RechercheTexte } from "@/components/admin/filtres/RechercheTexte";
import type { DreAnnuaire } from "@/lib/api/client";
import {
  ACTIONS_DECISIONS,
  CAUSES,
  CAUSES_BAISSE,
  CAUSES_SORTIE,
  ETATS_LIGNE,
  type RechercheClassement,
  TRIS,
  TYPES_A_VALIDER,
} from "@/lib/classement-gestion";
import { libellePeriode } from "@/lib/dates";

type Changement = Partial<RechercheClassement>;

// Un nombre saisi : envoyé quand le champ perd le focus ou par Entrée, pas à chaque chiffre.
function ChampNombre({
  libelle,
  valeur,
  min,
  onChange,
}: {
  libelle: string;
  valeur: number | undefined;
  min: number;
  onChange: (n: number | undefined) => void;
}) {
  const id = useId();
  const [texte, setTexte] = useState(valeur?.toString() ?? "");
  useEffect(() => setTexte(valeur?.toString() ?? ""), [valeur]);
  const envoyer = () => {
    const n = texte.trim() === "" ? undefined : Number(texte);
    if (n !== undefined && (!Number.isInteger(n) || n < min))
      return setTexte(valeur?.toString() ?? "");
    if (n !== valeur) onChange(n);
  };
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-xs font-bold text-muted-foreground">
        {libelle}
      </label>
      <input
        id={id}
        type="number"
        inputMode="numeric"
        min={min}
        value={texte}
        onChange={(e) => setTexte(e.target.value)}
        onBlur={envoyer}
        onKeyDown={(e) => e.key === "Enter" && envoyer()}
        className={CHAMP}
      />
    </div>
  );
}

// Les libellés des valeurs choisies, en une pastille : « État : Classé, Masqué du public ».
const plusieurs = (
  titre: string,
  valeurs: readonly string[] | undefined,
  libelle: (v: string) => string,
) => (valeurs?.length ? `${titre} : ${valeurs.map(libelle).join(", ")}` : null);

const borne = (min: number | undefined, max: number | undefined, unite: string) =>
  min !== undefined && max !== undefined
    ? `${unite} de ${min} à ${max}`
    : min !== undefined
      ? `${unite} ≥ ${min}`
      : max !== undefined
        ? `${unite} ≤ ${max}`
        : null;

// Les filtres de l'onglet « Classement » (spec 079), leurs pastilles, le nombre de lignes et le tri.
export function FiltresClassement({
  recherche: r,
  annuaire,
  noms,
  total,
  onChange,
}: {
  recherche: RechercheClassement;
  annuaire: DreAnnuaire[];
  // Le nom des établissements et des clubs filtrés, renvoyé par l'API.
  noms: Record<string, string>;
  total: number;
  onChange: (changement: Changement) => void;
}) {
  const iesgs = annuaire
    .filter((d) => !r.dre || r.dre.includes(d.code))
    .flatMap((d) => d.iesg.map((i) => ({ ...i, dre: d.nom })));
  const nomIesg = (id: string) =>
    annuaire.flatMap((d) => d.iesg).find((i) => i.id === id)?.nom ?? "inconnue";
  // Une seule DRE ou une seule IESG choisie : la recherche d'établissement s'y limite.
  const seule = (v: readonly string[] | undefined) => (v?.length === 1 ? v[0] : undefined);
  const pastilles: Pastille<Changement>[] = [
    ["q", r.q && `« ${r.q} »`, { q: undefined }],
    [
      "dre",
      plusieurs("DRE", r.dre, (c) => annuaire.find((d) => d.code === c)?.nom ?? c),
      { dre: undefined, iesg: undefined, etablissement: undefined },
    ],
    ["iesg", plusieurs("IESG", r.iesg, nomIesg), { iesg: undefined, etablissement: undefined }],
    [
      "etablissement",
      r.etablissement && (noms[r.etablissement] ?? "Établissement choisi"),
      { etablissement: undefined },
    ],
    ["club", r.club && `Club : ${noms[r.club] ?? "choisi"}`, { club: undefined }],
    [
      "etat",
      plusieurs("État", r.etat, (e) => ETATS_LIGNE[e as keyof typeof ETATS_LIGNE]),
      { etat: undefined },
    ],
    [
      "cause",
      plusieurs("Cause", r.cause, (c) => CAUSES[c as keyof typeof CAUSES]),
      { cause: undefined },
    ],
    ["points", borne(r.pmin, r.pmax, "Points"), { pmin: undefined, pmax: undefined }],
    ["rang", borne(r.rmin, r.rmax, "Rang"), { rmin: undefined, rmax: undefined }],
    [
      "dates",
      libellePeriode(r.du, r.au) && `Décision : ${libellePeriode(r.du, r.au)?.toLowerCase()}`,
      { du: undefined, au: undefined },
    ],
  ];
  const nbFiltres = pastilles.filter(([cle, texte]) => cle !== "q" && texte).length;

  return (
    <div className="space-y-3">
      <PanneauFiltres
        nbFiltres={nbFiltres}
        recherche={
          <RechercheTexte
            valeur={r.q ?? ""}
            libelle="Rechercher une personne ou un club"
            placeholder="Nom, pseudonyme, identifiant, club, établissement…"
            onChange={(q) => onChange({ q })}
          />
        }
      >
        <ChoixMultiple
          libelle="DRE"
          valeurs={r.dre}
          options={annuaire.map((d) => [d.code, d.nom] as const)}
          tous="Toutes les DRE"
          onChange={(dre) => {
            // Les IESG des DRE retirées tombent avec elles.
            const gardees = annuaire
              .filter((d) => !dre || dre.includes(d.code))
              .flatMap((d) => d.iesg.map((i) => i.id));
            const iesg = r.iesg?.filter((id) => gardees.includes(id));
            onChange({ dre, iesg: iesg?.length ? iesg : undefined, etablissement: undefined });
          }}
        />
        <ChoixMultiple
          libelle="IESG"
          valeurs={r.iesg}
          options={iesgs.map(
            (i) => [i.id, r.dre?.length === 1 ? i.nom : `${i.nom} (${i.dre})`] as const,
          )}
          tous="Toutes les IESG"
          onChange={(iesg) => onChange({ iesg, etablissement: undefined })}
        />
        <ChoixEtablissement
          choisi={
            r.etablissement ? { id: r.etablissement, nom: noms[r.etablissement] ?? null } : null
          }
          dre={seule(r.dre)}
          iesg={seule(r.iesg)}
          onChange={(e) => onChange({ etablissement: e?.id })}
        />
        <ChoixMultiple
          libelle="État"
          valeurs={r.etat}
          options={Object.entries(ETATS_LIGNE) as [keyof typeof ETATS_LIGNE, string][]}
          tous="Tous les états"
          onChange={(etat) => onChange({ etat })}
        />
        <ChoixMultiple
          libelle="Cause"
          valeurs={r.cause}
          options={CAUSES_SORTIE.map((c) => [c, CAUSES[c]] as const)}
          tous="Toutes les causes"
          onChange={(cause) => onChange({ cause })}
        />
        <div className="grid grid-cols-2 gap-2">
          <ChampNombre
            libelle="Points min."
            valeur={r.pmin}
            min={0}
            onChange={(pmin) => onChange({ pmin })}
          />
          <ChampNombre
            libelle="Points max."
            valeur={r.pmax}
            min={0}
            onChange={(pmax) => onChange({ pmax })}
          />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <ChampNombre
            libelle="Rang min."
            valeur={r.rmin}
            min={1}
            onChange={(rmin) => onChange({ rmin })}
          />
          <ChampNombre
            libelle="Rang max."
            valeur={r.rmax}
            min={1}
            onChange={(rmax) => onChange({ rmax })}
          />
        </div>
        <Choix
          libelle="Trier par"
          valeur={r.tri}
          options={Object.entries(TRIS).filter(([c]) => c !== "rang")}
          tous="Rang"
          onChange={(tri) => onChange({ tri: tri as RechercheClassement["tri"] })}
        />
        <Periode
          du={r.du}
          au={r.au}
          onDu={(du) => onChange({ du })}
          onAu={(au) => onChange({ au })}
        />
        <p className="self-end pb-2 text-xs font-semibold text-muted-foreground sm:col-span-2">
          Les dates bornent la dernière décision sur la place : sortie, remise ou maintien.
        </p>
      </PanneauFiltres>

      <Pastilles pastilles={pastilles} onChange={onChange} />
      <Total total={total} inverse={r.inverse} onChange={onChange} />
    </div>
  );
}

function Total({
  total,
  inverse,
  onChange,
}: {
  total: number;
  inverse: true | undefined;
  onChange: (changement: Changement) => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <p className="text-sm font-bold text-muted-foreground" aria-live="polite">
        {total === 0 ? "Aucune ligne" : total === 1 ? "1 ligne" : `${total} lignes`}
      </p>
      <button
        type="button"
        onClick={() => onChange({ inverse: inverse ? undefined : true })}
        className="inline-flex items-center gap-1.5 rounded-full border bg-white px-3 py-1.5 text-xs font-bold"
      >
        {inverse ? (
          <ArrowUpNarrowWide aria-hidden className="size-4" />
        ) : (
          <ArrowDownWideNarrow aria-hidden className="size-4" />
        )}
        {inverse ? "Ordre inversé" : "Ordre normal"}
      </button>
    </div>
  );
}

// Les filtres des onglets « À valider » et « Décisions » : recherche, type ou action, cause et dates.
export function FiltresSuivi({
  recherche: r,
  total,
  onChange,
}: {
  recherche: RechercheClassement;
  total: number;
  onChange: (changement: Changement) => void;
}) {
  const aValider = r.onglet === "a_valider";
  // Les causes des types choisis seulement : une cause de baisse n'a pas de sens pour une sortie.
  const causes = [
    ...(!r.type || r.type.includes("sortie_classement") ? CAUSES_SORTIE : []),
    ...(!r.type || r.type.includes("baisse_points") ? CAUSES_BAISSE : []),
  ];
  const pastilles: Pastille<Changement>[] = [
    ["q", r.q && `« ${r.q} »`, { q: undefined }],
    [
      "type",
      plusieurs("Type", r.type, (t) => TYPES_A_VALIDER[t as keyof typeof TYPES_A_VALIDER]),
      { type: undefined },
    ],
    [
      "cause",
      plusieurs("Cause", r.cause, (c) => CAUSES[c as keyof typeof CAUSES]),
      { cause: undefined },
    ],
    [
      "action",
      plusieurs(
        "Décision",
        r.action,
        (a) => ACTIONS_DECISIONS[a as keyof typeof ACTIONS_DECISIONS],
      ),
      { action: undefined },
    ],
    ["dates", libellePeriode(r.du, r.au), { du: undefined, au: undefined }],
  ];
  const nbFiltres = pastilles.filter(([cle, texte]) => cle !== "q" && texte).length;
  return (
    <div className="space-y-3">
      <PanneauFiltres
        nbFiltres={nbFiltres}
        recherche={
          <RechercheTexte
            valeur={r.q ?? ""}
            libelle={aValider ? "Rechercher une demande" : "Rechercher une décision"}
            placeholder={aValider ? "Nom, pseudonyme, club…" : "Nom, club, auteur, motif…"}
            onChange={(q) => onChange({ q })}
          />
        }
      >
        {aValider ? (
          <>
            <ChoixMultiple
              libelle="Type"
              valeurs={r.type}
              options={Object.entries(TYPES_A_VALIDER) as [keyof typeof TYPES_A_VALIDER, string][]}
              tous="Sorties et baisses"
              onChange={(type) => {
                const permises: string[] = [
                  ...(!type || type.includes("sortie_classement") ? CAUSES_SORTIE : []),
                  ...(!type || type.includes("baisse_points") ? CAUSES_BAISSE : []),
                ];
                const cause = r.cause?.filter((c) => permises.includes(c));
                onChange({ type, cause: cause?.length ? cause : undefined });
              }}
            />
            <ChoixMultiple
              libelle="Cause"
              valeurs={r.cause}
              options={causes.map((c) => [c, CAUSES[c]] as const)}
              tous="Toutes les causes"
              onChange={(cause) => onChange({ cause })}
            />
          </>
        ) : (
          <ChoixMultiple
            libelle="Décision"
            valeurs={r.action}
            options={
              Object.entries(ACTIONS_DECISIONS) as [keyof typeof ACTIONS_DECISIONS, string][]
            }
            tous="Toutes les décisions"
            onChange={(action) => onChange({ action })}
          />
        )}
        <Periode
          du={r.du}
          au={r.au}
          onDu={(du) => onChange({ du })}
          onAu={(au) => onChange({ au })}
        />
      </PanneauFiltres>
      <Pastilles pastilles={pastilles} onChange={onChange} />
      <p className="text-sm font-bold text-muted-foreground" aria-live="polite">
        {total === 0
          ? aValider
            ? "Aucune demande"
            : "Aucune décision"
          : `${total} ${aValider ? (total === 1 ? "demande" : "demandes") : total === 1 ? "décision" : "décisions"}`}
      </p>
    </div>
  );
}
