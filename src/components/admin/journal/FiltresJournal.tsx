import { Choix } from "@/components/admin/filtres/Choix";
import { ChoixEtablissement } from "@/components/admin/filtres/ChoixEtablissement";
import { PanneauFiltres } from "@/components/admin/filtres/PanneauFiltres";
import { type Pastille, Pastilles } from "@/components/admin/filtres/Pastilles";
import { Periode } from "@/components/admin/filtres/Periode";
import { RechercheTexte } from "@/components/admin/filtres/RechercheTexte";
import { ACTIONS_JOURNAL_TRIEES } from "@/lib/admin";
import type { DreAnnuaire } from "@/lib/api/client";
import { libellePeriode } from "@/lib/dates";
import {
  CATEGORIES_JOURNAL,
  categorieAction,
  type CategorieJournal,
  libelleAction,
  libelleCategorie,
  libelleProfil,
  libelleTypeCible,
  PROFILS_JOURNAL,
  type ProfilJournal,
  type RechercheJournal,
  SANS_AUTEUR,
} from "@/lib/journal";

// Les noms des personnes et objets choisis par un lien de la fiche, lus dans les lignes affichées.
export type NomsFiltres = {
  auteur?: string | null | undefined;
  concerne?: string | null | undefined;
  club?: string | null | undefined;
  etablissement?: string | null | undefined;
  cible?: string | null | undefined;
};

type Changement = Partial<RechercheJournal>;

export function FiltresJournal({
  recherche,
  annuaire,
  noms = {},
  onChange,
}: {
  recherche: RechercheJournal;
  annuaire: DreAnnuaire[];
  noms?: NomsFiltres;
  onChange: (changement: Changement) => void;
}) {
  const iesgs = annuaire
    .filter((d) => !recherche.dre || d.code === recherche.dre)
    .flatMap((d) => d.iesg.map((i) => ({ ...i, dre: d.nom })));
  const actions = ACTIONS_JOURNAL_TRIEES.filter(
    ([cle]) => !recherche.categorie || categorieAction(cle) === recherche.categorie,
  );

  const r = recherche;
  const iesg = annuaire.flatMap((d) => d.iesg).find((i) => i.id === r.iesg);
  const pastilles: Pastille<Changement>[] = [
    ["q", r.q && `« ${r.q} »`, { q: undefined }],
    ["categorie", r.categorie && libelleCategorie(r.categorie), { categorie: undefined }],
    ["action", r.action && libelleAction(r.action), { action: undefined }],
    [
      "profil_auteur",
      r.profil_auteur &&
        `Auteur : ${r.profil_auteur === SANS_AUTEUR ? "sans auteur" : libelleProfil(r.profil_auteur)}`,
      { profil_auteur: undefined },
    ],
    [
      "profil_concerne",
      r.profil_concerne && `Concerné : ${libelleProfil(r.profil_concerne)}`,
      { profil_concerne: undefined },
    ],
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
      r.etablissement && (noms.etablissement ?? "Établissement choisi"),
      { etablissement: undefined },
    ],
    ["auteur", r.auteur && `Opérations de ${noms.auteur ?? "cet auteur"}`, { auteur: undefined }],
    [
      "concerne",
      r.concerne && `Concernant ${noms.concerne ?? "cette personne"}`,
      { concerne: undefined },
    ],
    ["club", r.club && `Club : ${noms.club ?? "ce club"}`, { club: undefined }],
    [
      "cible",
      r.cible_type &&
        `${libelleTypeCible(r.cible_type)}${r.cible_id ? ` : ${noms.cible ?? "celui-ci"}` : ""}`,
      { cible_type: undefined, cible_id: undefined },
    ],
    ["dates", libellePeriode(r.depuis, r.avant), { depuis: undefined, avant: undefined }],
  ];
  const nbFiltres = [
    recherche.categorie,
    recherche.action,
    recherche.profil_auteur,
    recherche.profil_concerne,
    recherche.dre,
    recherche.iesg,
    recherche.etablissement,
    recherche.depuis || recherche.avant,
  ].filter(Boolean).length;

  return (
    <div className="space-y-3">
      <PanneauFiltres
        nbFiltres={nbFiltres}
        recherche={
          <RechercheTexte
            valeur={recherche.q ?? ""}
            libelle="Rechercher dans le journal"
            placeholder="Nom, identifiant, pseudonyme, club, établissement…"
            onChange={(q) => onChange({ q })}
          />
        }
      >
        <Choix
          libelle="Catégorie"
          valeur={recherche.categorie}
          options={CATEGORIES_JOURNAL.map((c) => [c.code, c.libelle])}
          tous="Toutes les catégories"
          onChange={(categorie) =>
            onChange({
              categorie: categorie as CategorieJournal | undefined,
              // Une action d'une autre catégorie ne se garde pas.
              action:
                recherche.action && categorieAction(recherche.action) === categorie
                  ? recherche.action
                  : undefined,
            })
          }
        />
        <Choix
          libelle="Action"
          valeur={recherche.action}
          options={actions}
          tous="Toutes les actions"
          onChange={(action) => onChange({ action })}
        />
        <Choix
          libelle="Profil de l'auteur"
          valeur={recherche.profil_auteur}
          options={[
            ...Object.entries(PROFILS_JOURNAL),
            [SANS_AUTEUR, "Sans auteur (automatique)"] as const,
          ]}
          tous="Tous les auteurs"
          onChange={(p) => onChange({ profil_auteur: p as RechercheJournal["profil_auteur"] })}
        />
        <Choix
          libelle="Profil de la personne concernée"
          valeur={recherche.profil_concerne}
          options={Object.entries(PROFILS_JOURNAL)}
          tous="Toutes les personnes concernées"
          onChange={(p) => onChange({ profil_concerne: p as ProfilJournal | undefined })}
        />
        <Choix
          libelle="DRE"
          valeur={recherche.dre}
          options={annuaire.map((d) => [d.code, d.nom])}
          tous="Toutes les DRE"
          onChange={(dre) =>
            onChange({
              dre,
              // L'IESG et l'établissement d'une autre DRE ne se gardent pas.
              iesg: undefined,
              etablissement: undefined,
            })
          }
        />
        <Choix
          libelle="IESG"
          valeur={recherche.iesg}
          options={iesgs.map((i) => [i.id, recherche.dre ? i.nom : `${i.nom} (${i.dre})`])}
          tous="Toutes les IESG"
          onChange={(iesg) => onChange({ iesg, etablissement: undefined })}
        />
        <ChoixEtablissement
          choisi={
            recherche.etablissement
              ? { id: recherche.etablissement, nom: noms.etablissement ?? null }
              : null
          }
          dre={recherche.dre}
          iesg={recherche.iesg}
          onChange={(e) => onChange({ etablissement: e?.id })}
        />
        <Periode
          du={recherche.depuis}
          au={recherche.avant}
          onDu={(depuis) => onChange({ depuis })}
          onAu={(avant) => onChange({ avant })}
        />
      </PanneauFiltres>

      <Pastilles pastilles={pastilles} onChange={onChange} />
    </div>
  );
}
