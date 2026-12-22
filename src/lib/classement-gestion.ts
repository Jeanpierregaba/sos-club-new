// Le module « Classement » de l'espace admin (spec 079) : onglets, filtres lus dans l'adresse, libellés.

export const ONGLETS_CLASSEMENT = [
  { code: "classement", libelle: "Classement" },
  { code: "a_valider", libelle: "À valider" },
  { code: "decisions", libelle: "Décisions" },
] as const;
export type OngletClassement = (typeof ONGLETS_CLASSEMENT)[number]["code"];

export const CATEGORIES = { eleves: "Élèves", encadreurs: "Encadrants", clubs: "Clubs" } as const;
export const PERIODES = { semestre: "Semestre en cours", historique: "Depuis le début" } as const;
export const ETATS_LIGNE = {
  classe: "Classé",
  a_valider: "Sortie à valider",
  maintenu: "Maintenu par décision",
  masque: "Masqué du public",
  sorti: "Hors du classement",
} as const;
export const TRIS = {
  rang: "Rang",
  points: "Points",
  nom: "Nom",
  date: "Dernière décision",
} as const;

// Pourquoi une sortie ou une baisse est demandée. Jamais montré au public ni aux autres membres.
export const CAUSES = {
  compte_efface: "Compte effacé",
  suppression_compte: "Suppression du compte demandée",
  compte_suspendu: "Compte suspendu",
  encadrant_non_verifie: "Encadrant pas encore validé",
  sans_affiliation: "Plus de club",
  club_hors_service: "Club hors service",
  fiche_incomplete: "Fiche à compléter",
  partage_retire: "Partage retiré",
  certificat_revoque: "Certificat révoqué",
  finale_corrigee: "Finale corrigée",
} as const;
export const CAUSES_SORTIE = [
  "compte_efface",
  "suppression_compte",
  "compte_suspendu",
  "encadrant_non_verifie",
  "sans_affiliation",
  "club_hors_service",
  "fiche_incomplete",
] as const satisfies readonly (keyof typeof CAUSES)[];
export const CAUSES_BAISSE = [
  "partage_retire",
  "certificat_revoque",
  "finale_corrigee",
] as const satisfies readonly (keyof typeof CAUSES)[];

export const TYPES_A_VALIDER = {
  sortie_classement: "Sorties",
  baisse_points: "Baisses de points",
} as const;

export const ACTIONS_DECISIONS = {
  demande_validee: "Demande validée",
  demande_refusee: "Demande refusée",
  demande_caduque: "Demande devenue sans objet",
  classement_sorti: "Sorti du classement",
  classement_remis: "Remis au classement",
  classements_masques: "Masqué des classements publics",
  classements_montres: "Réaffiché dans les classements publics",
} as const;

// Les filtres, tels qu'ils vivent dans l'adresse de la page. Sans `onglet` : « Classement ».
export type RechercheClassement = {
  onglet?: OngletClassement | undefined;
  categorie?: keyof typeof CATEGORIES | undefined;
  periode?: keyof typeof PERIODES | undefined;
  q?: string | undefined;
  dre?: string[] | undefined;
  iesg?: string[] | undefined;
  etablissement?: string | undefined;
  club?: string | undefined;
  etat?: (keyof typeof ETATS_LIGNE)[] | undefined;
  cause?: (keyof typeof CAUSES)[] | undefined;
  pmin?: number | undefined;
  pmax?: number | undefined;
  rmin?: number | undefined;
  rmax?: number | undefined;
  tri?: keyof typeof TRIS | undefined;
  inverse?: true | undefined;
  type?: (keyof typeof TYPES_A_VALIDER)[] | undefined;
  action?: (keyof typeof ACTIONS_DECISIONS)[] | undefined;
  du?: string | undefined;
  au?: string | undefined;
  page?: number | undefined;
};

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const JOUR = /^\d{4}-\d{2}-\d{2}$/;
const texte = (v: unknown, max: number) =>
  typeof v === "string" && v.trim() && v.length <= max ? v : undefined;
const uuid = (v: unknown) => (typeof v === "string" && UUID.test(v) ? v : undefined);
const jour = (v: unknown) =>
  typeof v === "string" &&
  JOUR.test(v) &&
  !Number.isNaN(Date.parse(v)) &&
  new Date(v).toISOString().startsWith(v)
    ? v
    : undefined;
const cle = <T extends object>(v: unknown, table: T) =>
  typeof v === "string" && Object.hasOwn(table, v) ? (v as keyof T) : undefined;
// Un choix multiple : une valeur seule ou une liste dans l'adresse ; les valeurs inconnues et les doublons tombent.
const liste = <T>(v: unknown, valide: (x: unknown) => T | undefined, max = 50): T[] | undefined => {
  const valeurs = [...new Set((Array.isArray(v) ? v : [v]).map(valide))].filter(
    (x): x is T => x !== undefined,
  );
  return valeurs.length ? valeurs.slice(0, max) : undefined;
};
const entier = (v: unknown, min: number) => {
  const n = typeof v === "number" ? v : typeof v === "string" ? Number(v) : NaN;
  return Number.isInteger(n) && n >= min && n <= 1_000_000 ? n : undefined;
};

export function lireRecherche(s: Record<string, unknown>): RechercheClassement {
  const onglet = ONGLETS_CLASSEMENT.find((o) => o.code === s["onglet"])?.code;
  const du = jour(s["du"]);
  const au = jour(s["au"]);
  // Des dates inversées, tapées ou venues de l'adresse : la fin tombe, plutôt qu'un refus de l'API.
  const commun = {
    q: texte(s["q"], 100),
    du,
    au: du && au && au < du ? undefined : au,
    page: entier(s["page"], 2),
  };
  if (onglet === "a_valider")
    return {
      onglet,
      ...commun,
      type: liste(s["type"], (v) => cle(v, TYPES_A_VALIDER)),
      cause: liste(s["cause"], (v) => cle(v, CAUSES)),
    };
  if (onglet === "decisions")
    return { onglet, ...commun, action: liste(s["action"], (v) => cle(v, ACTIONS_DECISIONS)) };
  return {
    ...commun,
    categorie: cle(s["categorie"], CATEGORIES),
    periode: cle(s["periode"], PERIODES),
    dre: liste(s["dre"], (v) => texte(v, 40), 20),
    iesg: liste(s["iesg"], uuid),
    etablissement: uuid(s["etablissement"]),
    club: uuid(s["club"]),
    etat: liste(s["etat"], (v) => cle(v, ETATS_LIGNE)),
    cause: liste(s["cause"], (v) => cle(v, CAUSES)),
    pmin: entier(s["pmin"], 0),
    pmax: entier(s["pmax"], 0),
    rmin: entier(s["rmin"], 1),
    rmax: entier(s["rmax"], 1),
    tri: cle(s["tri"], TRIS),
    inverse: s["inverse"] === true || s["inverse"] === "true" ? true : undefined,
  };
}

// Les paramètres de l'API pour l'onglet ouvert : seuls ceux de cet onglet partent.
export function parametresApi(r: RechercheClassement) {
  if (r.onglet === "a_valider")
    return { recherche: r.q, type: r.type, cause: r.cause, du: r.du, au: r.au, page: r.page };
  if (r.onglet === "decisions")
    return { recherche: r.q, action: r.action, du: r.du, au: r.au, page: r.page };
  return {
    categorie: r.categorie,
    periode: r.periode,
    recherche: r.q,
    dre: r.dre,
    iesg: r.iesg,
    etablissement: r.etablissement,
    club: r.club,
    etat: r.etat,
    cause: r.cause,
    points_min: r.pmin,
    points_max: r.pmax,
    rang_min: r.rmin,
    rang_max: r.rmax,
    du: r.du,
    au: r.au,
    tri: r.tri,
    inverse: r.inverse ? "true" : undefined,
    page: r.page,
  };
}

// Le nom d'une ligne : le pseudonyme public d'un élève, suivi du nom complet que seule l'équipe voit.
export function nomComplet(l: {
  prenom?: string | null;
  nom?: string | null;
  pseudonyme?: string | null;
}) {
  const complet = [l.prenom, l.nom].filter(Boolean).join(" ");
  return l.pseudonyme ? (complet ? `${l.pseudonyme} (${complet})` : l.pseudonyme) : complet;
}
