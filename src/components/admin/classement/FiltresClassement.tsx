import { ArrowDownWideNarrow, ArrowUpNarrowWide } from "lucide-react";
import { useEffect, useId, useState } from "react";

import { Choix } from "@/components/admin/filtres/Choix";
import { ChoixEtablissement } from "@/components/admin/filtres/ChoixEtablissement";
import { CHAMP } from "@/components/admin/filtres/champ";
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
  nomEtablissement,
  nomClub,
  total,
  onChange,
}: {
  recherche: RechercheClassement;
  annuaire: DreAnnuaire[];
  nomEtablissement: string | null | undefined;
  nomClub: string | null | undefined;
  total: number;
  onChange: (changement: Changement) => void;
}) {
  const iesgs = annuaire
    .filter((d) => !r.dre || d.code === r.dre)
    .flatMap((d) => d.iesg.map((i) => ({ ...i, dre: d.nom })));
  const iesg = iesgs.find((i) => i.id === r.iesg);
  const pastilles: Pastille<Changement>[] = [
    ["q", r.q && `« ${r.q} »`, { q: undefined }],
    [
      "dre",
      r.dre && `DRE ${annuaire.find((d) => d.code === r.dre)?.nom ?? r.dre}`,
      { dre: undefined, iesg: undefined, etablissement: undefined },
    ],
    [
      "iesg",
      r.iesg && `IESG ${iesg?.nom ?? ""}`.trim(),
      { iesg: undefined, etablissement: undefined },
    ],
    [
      "etablissement",
      r.etablissement && (nomEtablissement ?? "Établissement choisi"),
      { etablissement: undefined },
    ],
    ["club", r.club && `Club : ${nomClub ?? "choisi"}`, { club: undefined }],
    ["etat", r.etat && ETATS_LIGNE[r.etat], { etat: undefined }],
    ["cause", r.cause && `Cause : ${CAUSES[r.cause]}`, { cause: undefined }],
    ["points", borne(r.pmin, r.pmax, "Points"), { pmin: undefined, pmax: undefined }],
    ["rang", borne(r.rmin, r.rmax, "Rang"), { rmin: undefined, rmax: undefined }],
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
        <Choix
          libelle="DRE"
          valeur={r.dre}
          options={annuaire.map((d) => [d.code, d.nom])}
          tous="Toutes les DRE"
          onChange={(code) => onChange({ dre: code, iesg: undefined, etablissement: undefined })}
        />
        <Choix
          libelle="IESG"
          valeur={r.iesg}
          options={iesgs.map((i) => [i.id, r.dre ? i.nom : `${i.nom} (${i.dre})`])}
          tous="Toutes les IESG"
          onChange={(id) => onChange({ iesg: id, etablissement: undefined })}
        />
        <ChoixEtablissement
          choisi={r.etablissement ? { id: r.etablissement, nom: nomEtablissement ?? null } : null}
          dre={r.dre}
          iesg={r.iesg}
          onChange={(e) => onChange({ etablissement: e?.id })}
        />
        <Choix
          libelle="État"
          valeur={r.etat}
          options={Object.entries(ETATS_LIGNE)}
          tous="Tous les états"
          onChange={(etat) => onChange({ etat: etat as RechercheClassement["etat"] })}
        />
        <Choix
          libelle="Cause"
          valeur={r.cause}
          options={CAUSES_SORTIE.map((c) => [c, CAUSES[c]])}
          tous="Toutes les causes"
          onChange={(cause) => onChange({ cause: cause as RechercheClassement["cause"] })}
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
  const causes =
    r.type === "baisse_points"
      ? CAUSES_BAISSE
      : r.type
        ? CAUSES_SORTIE
        : [...CAUSES_SORTIE, ...CAUSES_BAISSE];
  const pastilles: Pastille<Changement>[] = [
    ["q", r.q && `« ${r.q} »`, { q: undefined }],
    ["type", r.type && TYPES_A_VALIDER[r.type], { type: undefined }],
    ["cause", r.cause && `Cause : ${CAUSES[r.cause]}`, { cause: undefined }],
    ["action", r.action && ACTIONS_DECISIONS[r.action], { action: undefined }],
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
            <Choix
              libelle="Type"
              valeur={r.type}
              options={Object.entries(TYPES_A_VALIDER)}
              tous="Sorties et baisses"
              onChange={(type) =>
                onChange({ type: type as RechercheClassement["type"], cause: undefined })
              }
            />
            <Choix
              libelle="Cause"
              valeur={r.cause}
              options={causes.map((c) => [c, CAUSES[c]])}
              tous="Toutes les causes"
              onChange={(cause) => onChange({ cause: cause as RechercheClassement["cause"] })}
            />
          </>
        ) : (
          <Choix
            libelle="Décision"
            valeur={r.action}
            options={Object.entries(ACTIONS_DECISIONS)}
            tous="Toutes les décisions"
            onChange={(action) => onChange({ action: action as RechercheClassement["action"] })}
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
