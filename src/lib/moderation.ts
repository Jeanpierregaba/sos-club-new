import type { ApercuModeration, EtatContenu } from "@/lib/api/client";

export type ActionRetire = "modifier" | "republier" | "renvoyer" | "abandonner";

// Les actions sur un contenu retiré du site (spec 074), dans l'ordre des boutons. L'API dit ce que le collaborateur
// peut faire (droits, type, version de l'auteur en cours) ; le site n'en déduit que l'affichage.
export function actionsRetire(
  apercu: Pick<
    ApercuModeration,
    "etat" | "brouillon_equipe" | "edition_possible" | "republication_possible" | "renvoi_possible"
  >,
): ActionRetire[] {
  if (apercu.etat !== "depublie") return [];
  const actions: ActionRetire[] = [];
  if (apercu.edition_possible) actions.push("modifier");
  if (apercu.republication_possible) actions.push("republier");
  if (apercu.renvoi_possible) actions.push("renvoyer");
  if (apercu.brouillon_equipe && apercu.edition_possible) actions.push("abandonner");
  return actions;
}

// La file (spec 078) ----------------------------------------------------------------------------------------------

// Les types du moteur de modération, dans l'ordre du filtre. Les types d'office paraissent sans validation : ils se
// lisent dans leur propre onglet et ne se comptent pas.
export const TYPES_MODERATION = [
  { code: "article", libelle: "Articles" },
  { code: "actualite", libelle: "Actualités des clubs" },
  { code: "fiche_club", libelle: "Fiches des clubs" },
  { code: "commentaire", libelle: "Commentaires", office: true },
  // Spec 038 : privés, approuvés sans publication.
  { code: "rapport_activite", libelle: "Rapports d'activité" },
  { code: "rapport_mensuel", libelle: "Rapports mensuels" },
  { code: "bilan_semestriel", libelle: "Bilans semestriels" },
  // Spec 041 : décidés avec le droit « agenda : approuver ».
  { code: "evenement", libelle: "Événements de l'agenda" },
  // Spec 044 : retirés avec le droit « partages : approuver ».
  { code: "partage", libelle: "Partages déclarés", office: true },
  // Spec 058 : les forums publics et chacun de leurs messages.
  { code: "forum", libelle: "Forums publics" },
  { code: "message_forum", libelle: "Messages des forums" },
  // Spec 061 : décidés avec le droit « Contenus : approuver ».
  { code: "article_equipe", libelle: "Articles de l'équipe" },
] as const satisfies readonly { code: string; libelle: string; office?: true }[];
export type TypeModeration = (typeof TYPES_MODERATION)[number]["code"];

export const ONGLETS_MODERATION = [
  { code: "en_attente", libelle: "À modérer" },
  { code: "publie", libelle: "Publiés" },
  { code: "automatiques", libelle: "Commentaires et partages" },
  { code: "a_corriger", libelle: "À corriger" },
  { code: "refuse", libelle: "Refusés" },
  { code: "depublie", libelle: "Retirés" },
] as const satisfies readonly { code: EtatContenu | "automatiques"; libelle: string }[];
export type OngletModeration = (typeof ONGLETS_MODERATION)[number]["code"];

const estDOffice = (t: (typeof TYPES_MODERATION)[number]) => "office" in t;

// Les types qu'un onglet peut contenir. Les refusés et les retirés les gardent tous.
export function typesDeLOnglet(onglet: OngletModeration) {
  if (onglet === "refuse" || onglet === "depublie") return TYPES_MODERATION.slice();
  return TYPES_MODERATION.filter((t) => estDOffice(t) === (onglet === "automatiques"));
}

export const PROFILS_AUTEUR = {
  eleve: "Élève",
  encadreur: "Encadrant",
  collaborateur: "Équipe",
  visiteur: "Visiteur",
} as const;
export const VERSIONS = {
  premiere: "Première publication",
  nouvelle: "Nouvelle version",
} as const;
export const PHOTOS = { avec: "Avec photos", sans: "Sans photo" } as const;

// Les filtres de la file, tels qu'ils vivent dans l'adresse de la page. Sans `etat` : « À modérer ».
export type RechercheModeration = {
  etat?: OngletModeration | undefined;
  q?: string | undefined;
  type?: TypeModeration | undefined;
  axe?: string | undefined;
  profil?: keyof typeof PROFILS_AUTEUR | undefined;
  dre?: string | undefined;
  iesg?: string | undefined;
  etablissement?: string | undefined;
  club?: string | undefined;
  version?: keyof typeof VERSIONS | undefined;
  photos?: keyof typeof PHOTOS | undefined;
  du?: string | undefined;
  au?: string | undefined;
  ordre?: "ancien" | undefined;
  page?: number | undefined;
};

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const JOUR = /^\d{4}-\d{2}-\d{2}$/;
const texte = (v: unknown, max: number) =>
  typeof v === "string" && v.trim() && v.length <= max ? v : undefined;
const uuid = (v: unknown) => (typeof v === "string" && UUID.test(v) ? v : undefined);
// Un jour impossible (« 2026-02-31 ») serait refusé par l'API : ignoré, comme tout filtre mal formé.
const jour = (v: unknown) =>
  typeof v === "string" &&
  JOUR.test(v) &&
  !Number.isNaN(Date.parse(v)) &&
  new Date(v).toISOString().startsWith(v)
    ? v
    : undefined;
const cle = <T extends object>(v: unknown, table: T) =>
  typeof v === "string" && Object.hasOwn(table, v) ? (v as keyof T) : undefined;

export function lireRecherche(s: Record<string, unknown>): RechercheModeration {
  let etat: OngletModeration =
    ONGLETS_MODERATION.find((o) => o.code === s["etat"])?.code ?? "en_attente";
  const demande = TYPES_MODERATION.find((t) => t.code === s["type"]);
  // Une ancienne adresse (« les commentaires publiés ») mène à l'onglet où ces contenus se lisent maintenant.
  if (demande && estDOffice(demande) && (etat === "en_attente" || etat === "publie"))
    etat = "automatiques";
  // Un commentaire et un partage n'ont ni axe, ni photo, ni nouvelle version.
  const redige = etat !== "automatiques";
  const du = jour(s["du"]);
  const au = jour(s["au"]);
  const page = Number(s["page"]);
  const brut: RechercheModeration = {
    etat: etat === "en_attente" ? undefined : etat,
    q: texte(s["q"], 100),
    type: typesDeLOnglet(etat).find((t) => t.code === demande?.code)?.code,
    axe: redige ? texte(s["axe"], 40) : undefined,
    profil: cle(s["profil"], PROFILS_AUTEUR),
    dre: texte(s["dre"], 30),
    iesg: uuid(s["iesg"]),
    etablissement: uuid(s["etablissement"]),
    club: texte(s["club"], 100),
    version: redige ? cle(s["version"], VERSIONS) : undefined,
    photos: redige ? cle(s["photos"], PHOTOS) : undefined,
    du,
    // Des dates inversées seraient refusées par l'API : la première l'emporte.
    au: du && au && du > au ? undefined : au,
    ordre: s["ordre"] === "ancien" ? "ancien" : undefined,
    page: page > 1 && page <= 10_000 ? Math.floor(page) : undefined,
  };
  return Object.fromEntries(
    Object.entries(brut).filter(([, v]) => v !== undefined),
  ) as RechercheModeration;
}

// Les mêmes filtres dans un autre onglet : le type ne se garde que s'il y existe, et la lecture reprend au début.
export function changerDOnglet(
  recherche: RechercheModeration,
  onglet: OngletModeration,
): RechercheModeration {
  return lireRecherche({
    ...recherche,
    etat: onglet,
    page: undefined,
    type: typesDeLOnglet(onglet).some((t) => t.code === recherche.type)
      ? recherche.type
      : undefined,
  });
}

export function parametresApi({ etat, ...filtres }: RechercheModeration) {
  return etat === "automatiques"
    ? { ...filtres, automatiques: "true" }
    : { ...filtres, etat: etat ?? "en_attente" };
}
