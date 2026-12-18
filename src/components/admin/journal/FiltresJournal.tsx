import { Loader2, Search, SlidersHorizontal, X } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

import { ACTIONS_JOURNAL_TRIEES } from "@/lib/admin";
import {
  chercherEtablissements,
  type DreAnnuaire,
  type EtablissementTrouve,
} from "@/lib/api/client";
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

const CHAMP =
  "h-10 min-w-0 rounded-full border bg-white px-4 text-sm font-semibold outline-none focus:border-logo-blue";

// Les noms des personnes et objets choisis par un lien de la fiche, lus dans les lignes affichées.
export type NomsFiltres = {
  auteur?: string | null | undefined;
  concerne?: string | null | undefined;
  club?: string | null | undefined;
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

  // Sur un téléphone, les filtres se replient sous un bouton : la liste reste à portée de pouce.
  const [deplies, setDeplies] = useState(false);
  const idFiltres = useId();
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
      <div className="flex gap-2">
        <div className="min-w-0 flex-1">
          <RechercheTexte valeur={recherche.q ?? ""} onChange={(q) => onChange({ q })} />
        </div>
        <button
          type="button"
          onClick={() => setDeplies((d) => !d)}
          aria-expanded={deplies}
          aria-controls={idFiltres}
          className="inline-flex h-11 shrink-0 items-center gap-1.5 rounded-full border bg-white px-4 text-sm font-bold sm:hidden"
        >
          <SlidersHorizontal aria-hidden className="size-4" /> Filtres
          {nbFiltres > 0 && ` (${nbFiltres})`}
        </button>
      </div>

      <div
        id={idFiltres}
        className={`${deplies ? "grid" : "hidden"} gap-2 sm:grid sm:grid-cols-2 lg:grid-cols-4`}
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
              etablissement_nom: undefined,
            })
          }
        />
        <Choix
          libelle="IESG"
          valeur={recherche.iesg}
          options={iesgs.map((i) => [i.id, recherche.dre ? i.nom : `${i.nom} (${i.dre})`])}
          tous="Toutes les IESG"
          onChange={(iesg) =>
            onChange({ iesg, etablissement: undefined, etablissement_nom: undefined })
          }
        />
        <ChoixEtablissementJournal
          choisi={
            recherche.etablissement
              ? { id: recherche.etablissement, nom: recherche.etablissement_nom ?? null }
              : null
          }
          dre={recherche.dre}
          iesg={recherche.iesg}
          onChange={(e) =>
            onChange({ etablissement: e?.id, etablissement_nom: e?.nom ?? undefined })
          }
        />
        <div className="grid grid-cols-2 gap-2">
          <label className="flex min-w-0 flex-col gap-1 text-xs font-bold text-muted-foreground">
            Du
            <input
              type="date"
              value={recherche.depuis ?? ""}
              onChange={(e) => onChange({ depuis: e.target.value || undefined })}
              className={CHAMP}
            />
          </label>
          <label className="flex min-w-0 flex-col gap-1 text-xs font-bold text-muted-foreground">
            Au
            <input
              type="date"
              value={recherche.avant ?? ""}
              onChange={(e) => onChange({ avant: e.target.value || undefined })}
              className={CHAMP}
            />
          </label>
        </div>
      </div>

      <Pastilles recherche={recherche} annuaire={annuaire} noms={noms} onChange={onChange} />
    </div>
  );
}

// La recherche part 300 ms après la dernière frappe, ou tout de suite par Entrée. Une seule lettre n'est pas envoyée.
function RechercheTexte({ valeur, onChange }: { valeur: string; onChange: (q?: string) => void }) {
  const [texte, setTexte] = useState(valeur);
  const envoye = useRef(valeur);
  useEffect(() => {
    // Un filtre effacé ailleurs (pastille, « Tout effacer ») vide aussi le champ.
    if (valeur !== envoye.current) {
      envoye.current = valeur;
      setTexte(valeur);
    }
  }, [valeur]);

  const envoyer = (brut: string) => {
    const propre = brut.trim();
    const q = propre.length >= 2 ? propre : undefined;
    if ((q ?? "") === envoye.current) return;
    envoye.current = q ?? "";
    onChange(q);
  };
  useEffect(() => {
    const minuteur = setTimeout(() => envoyer(texte), 300);
    return () => clearTimeout(minuteur);
    // `envoyer` ne dépend que du texte et de la dernière valeur envoyée.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [texte]);

  return (
    <div className="relative">
      <Search
        aria-hidden
        className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
      />
      <input
        type="search"
        value={texte}
        maxLength={100}
        onChange={(e) => setTexte(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && envoyer(texte)}
        aria-label="Rechercher dans le journal"
        placeholder="Nom, identifiant, pseudonyme, club, établissement…"
        className={`${CHAMP} h-11 w-full pl-10`}
      />
    </div>
  );
}

function Choix({
  libelle,
  valeur,
  options,
  tous,
  onChange,
}: {
  libelle: string;
  valeur: string | undefined;
  options: readonly (readonly [string, string])[];
  tous: string;
  onChange: (valeur: string | undefined) => void;
}) {
  const id = useId();
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-xs font-bold text-muted-foreground">
        {libelle}
      </label>
      <select
        id={id}
        value={valeur ?? ""}
        onChange={(e) => onChange(e.target.value || undefined)}
        className={CHAMP}
      >
        <option value="">{tous}</option>
        {options.map(([cle, texte]) => (
          <option key={cle} value={cle}>
            {texte}
          </option>
        ))}
      </select>
    </div>
  );
}

// Un établissement actif du référentiel, cherché par son nom dans la DRE ou l'IESG choisie.
function ChoixEtablissementJournal({
  choisi,
  dre,
  iesg,
  onChange,
}: {
  choisi: { id: string; nom: string | null } | null;
  dre: string | undefined;
  iesg: string | undefined;
  onChange: (e: { id: string; nom: string } | null) => void;
}) {
  const id = useId();
  const [texte, setTexte] = useState("");
  const [resultats, setResultats] = useState<EtablissementTrouve[] | null>(null);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState(false);

  useEffect(() => {
    const recherche = texte.trim();
    if (recherche.length < 2) {
      setResultats(null);
      return;
    }
    let annule = false;
    const minuteur = setTimeout(() => {
      setEnCours(true);
      setErreur(false);
      chercherEtablissements({ recherche, ...(dre && { dre }), ...(iesg && { iesg }) })
        .then((liste) => !annule && setResultats(liste))
        .catch(() => !annule && setErreur(true))
        .finally(() => !annule && setEnCours(false));
    }, 300);
    return () => {
      annule = true;
      clearTimeout(minuteur);
    };
  }, [texte, dre, iesg]);

  if (choisi)
    return (
      <div className="flex min-w-0 flex-col gap-1">
        <span className="text-xs font-bold text-muted-foreground">Établissement</span>
        <div className="flex h-10 items-center gap-2 rounded-full border border-logo-blue/40 bg-logo-blue/5 pl-4 pr-1 text-sm font-semibold">
          <span className="min-w-0 flex-1 truncate">{choisi.nom ?? "Établissement choisi"}</span>
          <button
            type="button"
            onClick={() => onChange(null)}
            aria-label="Retirer l'établissement"
            className="inline-flex size-8 shrink-0 items-center justify-center rounded-full hover:bg-white"
          >
            <X aria-hidden className="size-4" />
          </button>
        </div>
      </div>
    );

  return (
    <div className="relative flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-xs font-bold text-muted-foreground">
        Établissement
      </label>
      <input
        id={id}
        type="search"
        value={texte}
        onChange={(e) => setTexte(e.target.value)}
        placeholder="Nom de l'établissement"
        autoComplete="off"
        className={CHAMP}
      />
      {enCours && (
        <Loader2
          aria-hidden
          className="absolute bottom-3 right-3 size-4 animate-spin text-muted-foreground"
        />
      )}
      <div aria-live="polite">
        {erreur && (
          <p className="mt-1 text-xs font-semibold text-destructive">
            Recherche impossible pour le moment.
          </p>
        )}
        {resultats && resultats.length === 0 && !erreur && (
          <p className="mt-1 text-xs font-semibold text-muted-foreground">
            Aucun établissement trouvé.
          </p>
        )}
        {resultats && resultats.length > 0 && (
          <ul className="absolute inset-x-0 top-full z-20 mt-1 max-h-64 divide-y overflow-y-auto rounded-2xl border bg-white shadow-lg">
            {resultats.map((e) => (
              <li key={e.id}>
                <button
                  type="button"
                  onClick={() => {
                    onChange({ id: e.id, nom: e.nom });
                    setTexte("");
                  }}
                  className="w-full px-4 py-2 text-left text-sm hover:bg-mist-soft focus-visible:bg-mist-soft focus-visible:outline-none"
                >
                  <span className="block font-bold text-ink">{e.nom}</span>
                  <span className="block text-xs font-medium text-muted-foreground">
                    {e.iesg} · {e.dre}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

// Les filtres actifs, chacun avec sa croix, et « Tout effacer ».
function Pastilles({
  recherche,
  annuaire,
  noms,
  onChange,
}: {
  recherche: RechercheJournal;
  annuaire: DreAnnuaire[];
  noms: NomsFiltres;
  onChange: (changement: Changement) => void;
}) {
  const r = recherche;
  const iesg = annuaire.flatMap((d) => d.iesg).find((i) => i.id === r.iesg);
  const dates =
    r.depuis && r.avant
      ? `Du ${r.depuis} au ${r.avant}`
      : r.depuis
        ? `Depuis le ${r.depuis}`
        : r.avant
          ? `Jusqu'au ${r.avant}`
          : null;
  const pastilles: [cle: string, texte: string | null | false | undefined, retrait: Changement][] =
    [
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
        { dre: undefined, iesg: undefined, etablissement: undefined, etablissement_nom: undefined },
      ],
      [
        "iesg",
        r.iesg && `IESG ${iesg?.nom ?? ""}`.trim(),
        { iesg: undefined, etablissement: undefined, etablissement_nom: undefined },
      ],
      [
        "etablissement",
        r.etablissement && (r.etablissement_nom ?? "Établissement choisi"),
        { etablissement: undefined, etablissement_nom: undefined },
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
      ["dates", dates, { depuis: undefined, avant: undefined }],
    ];
  const actives = pastilles.filter(([, texte]) => texte);
  if (!actives.length) return null;
  const tout = Object.assign({}, ...actives.map(([, , retrait]) => retrait)) as Changement;

  return (
    <ul className="flex flex-wrap items-center gap-2" aria-label="Filtres actifs">
      {actives.map(([cle, texte, retrait]) => (
        <li
          key={cle}
          className="inline-flex max-w-full items-center gap-1 rounded-full bg-logo-blue/10 py-1 pl-3 pr-1 text-xs font-bold text-night"
        >
          <span className="truncate">{texte}</span>
          <button
            type="button"
            onClick={() => onChange(retrait)}
            aria-label={`Retirer le filtre ${texte}`}
            className="inline-flex size-6 shrink-0 items-center justify-center rounded-full hover:bg-white"
          >
            <X aria-hidden className="size-3.5" />
          </button>
        </li>
      ))}
      <li>
        <button
          type="button"
          onClick={() => onChange(tout)}
          className="rounded-full px-3 py-1 text-xs font-bold text-logo-blue hover:underline"
        >
          Tout effacer
        </button>
      </li>
    </ul>
  );
}
