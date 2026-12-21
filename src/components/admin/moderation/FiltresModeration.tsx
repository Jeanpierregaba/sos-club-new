import { ArrowDownWideNarrow, ArrowUpNarrowWide } from "lucide-react";

import { Choix } from "@/components/admin/filtres/Choix";
import { ChoixEtablissement } from "@/components/admin/filtres/ChoixEtablissement";
import { PanneauFiltres } from "@/components/admin/filtres/PanneauFiltres";
import { type Pastille, Pastilles } from "@/components/admin/filtres/Pastilles";
import { Periode } from "@/components/admin/filtres/Periode";
import { RechercheTexte } from "@/components/admin/filtres/RechercheTexte";
import type { AxePublic, DreAnnuaire } from "@/lib/api/client";
import { libellePeriode } from "@/lib/dates";
import {
  PHOTOS,
  PROFILS_AUTEUR,
  type RechercheModeration,
  TYPES_MODERATION,
  typesDeLOnglet,
  VERSIONS,
} from "@/lib/moderation";

type Changement = Partial<RechercheModeration>;

// Les filtres de la file de modération (spec 078), leurs pastilles, le nombre de contenus trouvés et le sens du tri.
export function FiltresModeration({
  recherche: r,
  axes,
  annuaire,
  dreImposee,
  nomEtablissement,
  total,
  onChange,
}: {
  recherche: RechercheModeration;
  axes: AxePublic[];
  annuaire: DreAnnuaire[];
  // La DRE d'un collaborateur régional : il ne voit que la sienne, sans avoir à la choisir.
  dreImposee: string | null;
  nomEtablissement: string | null | undefined;
  total: number;
  onChange: (changement: Changement) => void;
}) {
  const dre = dreImposee ?? r.dre;
  const iesgs = annuaire
    .filter((d) => !dre || d.code === dre)
    .flatMap((d) => d.iesg.map((i) => ({ ...i, dre: d.nom })));
  const iesg = iesgs.find((i) => i.id === r.iesg);
  // Un commentaire et un partage n'ont ni axe, ni photo, ni nouvelle version.
  const redige = r.etat !== "automatiques";
  const types = typesDeLOnglet(r.etat ?? "en_attente");
  const pastilles: Pastille<Changement>[] = [
    ["q", r.q && `« ${r.q} »`, { q: undefined }],
    [
      "type",
      r.type && TYPES_MODERATION.find((t) => t.code === r.type)?.libelle,
      { type: undefined },
    ],
    ["axe", r.axe && (axes.find((a) => a.code === r.axe)?.libelle ?? r.axe), { axe: undefined }],
    ["profil", r.profil && `Auteur : ${PROFILS_AUTEUR[r.profil]}`, { profil: undefined }],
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
    ["club", r.club && `Club : ${r.club}`, { club: undefined }],
    ["version", r.version && VERSIONS[r.version], { version: undefined }],
    ["photos", r.photos && PHOTOS[r.photos], { photos: undefined }],
    ["dates", libellePeriode(r.du, r.au), { du: undefined, au: undefined }],
  ];
  // La recherche reste visible sur un téléphone : elle ne compte pas parmi les filtres repliés.
  const nbFiltres = pastilles.filter(([cle, texte]) => cle !== "q" && texte).length;
  const ancien = r.ordre === "ancien";

  return (
    <div className="space-y-3">
      <PanneauFiltres
        nbFiltres={nbFiltres}
        recherche={
          <RechercheTexte
            valeur={r.q ?? ""}
            libelle="Rechercher un contenu"
            placeholder="Titre, texte, auteur, club, établissement…"
            onChange={(q) => onChange({ q })}
          />
        }
      >
        <Choix
          libelle="Type de contenu"
          valeur={r.type}
          options={types.map((t) => [t.code, t.libelle])}
          tous="Tous les contenus"
          onChange={(type) => onChange({ type: type as RechercheModeration["type"] })}
        />
        {redige && (
          <Choix
            libelle="Axe"
            valeur={r.axe}
            options={axes.map((a) => [a.code, a.libelle])}
            tous="Tous les axes"
            onChange={(axe) => onChange({ axe })}
          />
        )}
        <Choix
          libelle="Profil de l'auteur"
          valeur={r.profil}
          options={Object.entries(PROFILS_AUTEUR)}
          tous="Tous les auteurs"
          onChange={(profil) => onChange({ profil: profil as RechercheModeration["profil"] })}
        />
        <RechercheTexte
          compact
          valeur={r.club ?? ""}
          libelle="Club"
          placeholder="Nom du club"
          onChange={(club) => onChange({ club })}
        />
        {!dreImposee && (
          <Choix
            libelle="DRE"
            valeur={r.dre}
            options={annuaire.map((d) => [d.code, d.nom])}
            tous="Toutes les DRE"
            // L'IESG et l'établissement d'une autre DRE ne se gardent pas.
            onChange={(code) => onChange({ dre: code, iesg: undefined, etablissement: undefined })}
          />
        )}
        <Choix
          libelle="IESG"
          valeur={r.iesg}
          options={iesgs.map((i) => [i.id, dre ? i.nom : `${i.nom} (${i.dre})`])}
          tous="Toutes les IESG"
          onChange={(id) => onChange({ iesg: id, etablissement: undefined })}
        />
        <ChoixEtablissement
          choisi={r.etablissement ? { id: r.etablissement, nom: nomEtablissement ?? null } : null}
          dre={dre}
          iesg={r.iesg}
          onChange={(e) => onChange({ etablissement: e?.id })}
        />
        {redige && (
          <Choix
            libelle="Version"
            valeur={r.version}
            options={Object.entries(VERSIONS)}
            tous="Toutes les versions"
            onChange={(version) => onChange({ version: version as RechercheModeration["version"] })}
          />
        )}
        {redige && (
          <Choix
            libelle="Photos"
            valeur={r.photos}
            options={Object.entries(PHOTOS)}
            tous="Avec ou sans photos"
            onChange={(photos) => onChange({ photos: photos as RechercheModeration["photos"] })}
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

      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-muted-foreground" aria-live="polite">
          {total} contenu{total > 1 ? "s" : ""}
        </p>
        <button
          type="button"
          onClick={() => onChange({ ordre: ancien ? undefined : "ancien" })}
          title="Inverser l'ordre"
          className="inline-flex h-10 items-center gap-2 rounded-full border bg-white px-4 text-sm font-bold text-logo-blue"
        >
          {ancien ? (
            <ArrowUpNarrowWide aria-hidden className="size-4" />
          ) : (
            <ArrowDownWideNarrow aria-hidden className="size-4" />
          )}
          {ancien ? "Du plus ancien au plus récent" : "Du plus récent au plus ancien"}
          <span className="sr-only"> : inverser l'ordre</span>
        </button>
      </div>
    </div>
  );
}
