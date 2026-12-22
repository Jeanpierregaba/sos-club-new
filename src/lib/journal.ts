// Le journal d'audit détaillé (spec 076) : catégories d'actions, profils, détails lisibles et liens de la fiche.
import { ACTIONS_JOURNAL } from "@/lib/admin";
import type { OperationJournal } from "@/lib/api/client";

export const CATEGORIES_JOURNAL = [
  { code: "comptes", libelle: "Comptes et connexions" },
  { code: "clubs", libelle: "Clubs, adhésions et encadrants" },
  { code: "validations", libelle: "Demandes à valider" },
  { code: "contenus", libelle: "Contenus et modération" },
  { code: "forums", libelle: "Forums" },
  { code: "points", libelle: "Points, quiz et certification" },
  { code: "genie", libelle: "Génie Imhotep" },
  { code: "referentiel", libelle: "Référentiel" },
  { code: "donnees", libelle: "Données personnelles et exports" },
  { code: "administration", libelle: "Administration et site" },
] as const;
export type CategorieJournal = (typeof CATEGORIES_JOURNAL)[number]["code"];

// La première règle qui reconnaît l'action donne sa catégorie : l'ordre compte (« rapports_exportes » est un export,
// « rapport_activite_soumis » un contenu). `src/test/journal.test.ts` vérifie que chaque action en a une.
const REGLES: [CategorieJournal, RegExp][] = [
  [
    "donnees",
    /^(effacement_|compte_efface|classements_|export_|rapports_exportes|activite_exportee|fiche_eleve_consultee)/,
  ],
  // Spec 079 : suppressions, retraits, changements d'établissement, sorties du classement et baisses de points.
  ["validations", /^demande_(ouverte|annulee|validee|refusee|caduque)$/],
  ["genie", /^genie_/],
  ["forums", /^(forum_|message_forum_)/],
  ["referentiel", /^(referentiel_|etablissement_|doublon_|club_fusionne)/],
  [
    "points",
    /^(points_|classement_|semestre_|bareme_|cloture_|validation_annulee|palmares_|candidat_|annee_|quiz_|certificat_|certification_|carte_|ancien_eleve)/,
  ],
  [
    "comptes",
    /^(connexion|echec_|double_auth_|codes_secours|inscription_|email_confirme|mot_de_passe_|lien_mot_de_passe|profil_|fiche_eleve_|pseudonyme_|inscrit_)/,
  ],
  ["clubs", /^(club_|adhesion_|rattachement_|demande_club|desistement_|encadreur_)/],
  [
    "administration",
    /^(collaborateur_|invitation_|droits_|role_|super_admin_|acces_refuse|fin_acces|maintenance_|annonce_|comptes_de_|donnees_de_test)/,
  ],
  [
    "contenus",
    /^(article|commentaire|actualite|fiche_club|evenement|partage|rapport_activite|rapport_mensuel|bilan_semestriel|photo|bibliotheque)_/,
  ],
];

export function categorieAction(action: string): CategorieJournal | null {
  return REGLES.find(([, regle]) => regle.test(action))?.[0] ?? null;
}

export const libelleCategorie = (code: string | null | undefined) =>
  CATEGORIES_JOURNAL.find((c) => c.code === code)?.libelle ?? "Autre";

// Les actions d'une catégorie, envoyées à l'API pour filtrer.
export const actionsDeCategorie = (code: CategorieJournal) =>
  Object.keys(ACTIONS_JOURNAL).filter((a) => categorieAction(a) === code);

export const libelleAction = (action: string) => ACTIONS_JOURNAL[action] ?? action;

export const PROFILS_JOURNAL = {
  eleve: "Élève",
  encadreur: "Encadrant",
  admin: "Collaborateur",
  visiteur: "Visiteur",
  invite: "Joueur invité",
} as const;
export type ProfilJournal = keyof typeof PROFILS_JOURNAL;
export const SANS_AUTEUR = "aucun";

export const libelleProfil = (profil: string | null | undefined) =>
  profil && profil in PROFILS_JOURNAL ? PROFILS_JOURNAL[profil as ProfilJournal] : null;

// Le type d'une cible, en clair.
const TYPES_CIBLE: Record<string, string> = {
  utilisateur: "Compte",
  collaborateur: "Collaborateur",
  adhesion: "Adhésion",
  club: "Club",
  contenu: "Contenu",
  forum: "Forum",
  forum_message: "Message de forum",
  genie_inscription: "Inscription au Génie Imhotep",
  genie_edition: "Édition du Génie Imhotep",
  genie_rencontre: "Rencontre du Génie Imhotep",
  genie_qualification: "Qualification du Génie Imhotep",
  genie_prime: "Prime du Génie Imhotep",
  rattachement: "Rattachement d'un encadrant",
  etablissement: "Établissement",
  iesg: "IESG",
  dre: "DRE",
  axe: "Axe",
  type_activite: "Type d'activité",
  evenement: "Événement",
  quiz: "Quiz",
  ressource: "Document de la bibliothèque",
  role: "Rôle",
  semestre: "Semestre",
  mouvement_points: "Mouvement de points",
  export: "Export",
  etat_site: "Réglages du site",
  carte: "Carte membre",
  annee_academique: "Année scolaire",
  regles_badges: "Règles des badges",
  rapport: "Rapport",
  parametres_quiz: "Réglages des quiz",
  certification: "Certification",
  certificat: "Certificat",
  bareme: "Barème",
  annonce: "Annonce",
  activite: "Activité",
};
export const libelleTypeCible = (type: string | null | undefined) =>
  type ? (TYPES_CIBLE[type] ?? type.replaceAll("_", " ")) : null;

// Les cibles dont l'API donne le nom (`cible_libelle`, spec 076).
const AVEC_LIBELLE = new Set([
  "contenu",
  "evenement",
  "forum",
  "forum_message",
  "club",
  "etablissement",
  "iesg",
  "dre",
  "quiz",
  "ressource",
  "genie_edition",
]);

// La personne ou l'objet concerné, en une ligne.
export function libelleConcerne(e: OperationJournal): string | null {
  if (e.concerne) {
    if (e.concerne.efface) return "Compte effacé";
    return e.concerne.libelle ?? "Introuvable";
  }
  if (e.cible_libelle) return e.cible_libelle;
  // Un objet qui a un nom (un contenu, un club…) mais qui n'existe plus.
  if (e.cible_id && e.cible_type && AVEC_LIBELLE.has(e.cible_type)) return "Introuvable";
  return null;
}

type Lien = { to: string; params: Record<string, string> };

// La fiche d'inscrit de la personne concernée, si son compte existe encore.
export function lienPersonne(e: OperationJournal): Lien | null {
  const p = e.concerne;
  // Un collaborateur n'a pas de fiche d'inscrit, un joueur invité non plus.
  if (!p || p.efface || !p.libelle || p.profil === "invite" || p.profil === "admin") return null;
  return { to: "/admin/inscrits/$id", params: { id: p.id } };
}

// La page de l'espace admin de l'objet visé, quand il en a une (une personne passe par `lienPersonne`).
export function lienCible(e: OperationJournal): Lien | null {
  const id = e.cible_id;
  if (!id) return null;
  switch (e.cible_type) {
    case "collaborateur":
      return { to: "/admin/collaborateurs/$id", params: { id } };
    case "forum":
      return { to: "/admin/forums/$id", params: { id } };
    case "quiz":
      return { to: "/admin/quiz/$id", params: { id } };
    case "ressource":
      return { to: "/admin/bibliotheque/$id", params: { id } };
    case "genie_edition":
      return { to: "/admin/genie-imhotep/$editionId", params: { editionId: id } };
    default:
      return null;
  }
}

// Les détails « avant / après » d'une modification, champ par champ, pour les montrer côte à côte.
export function comparaison(
  details: Record<string, unknown>,
): { champ: string; avant: unknown; apres: unknown }[] | null {
  const { avant, apres } = details;
  const objet = (v: unknown): v is Record<string, unknown> =>
    typeof v === "object" && v !== null && !Array.isArray(v);
  if (!objet(avant) && !objet(apres)) return null;
  const a = objet(avant) ? avant : {};
  const b = objet(apres) ? apres : {};
  return [...new Set([...Object.keys(a), ...Object.keys(b)])].map((champ) => ({
    champ,
    avant: a[champ],
    apres: b[champ],
  }));
}

// Les filtres du journal, tels qu'ils vivent dans l'adresse de la page.
export type RechercheJournal = {
  q?: string | undefined;
  categorie?: CategorieJournal | undefined;
  action?: string | undefined;
  profil_auteur?: ProfilJournal | typeof SANS_AUTEUR | undefined;
  profil_concerne?: ProfilJournal | undefined;
  dre?: string | undefined;
  iesg?: string | undefined;
  etablissement?: string | undefined;
  auteur?: string | undefined;
  concerne?: string | undefined;
  club?: string | undefined;
  cible_type?: string | undefined;
  cible_id?: string | undefined;
  depuis?: string | undefined;
  avant?: string | undefined;
  page?: number | undefined;
  entree?: string | undefined;
};

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const JOUR = /^\d{4}-\d{2}-\d{2}$/;
const texte = (v: unknown, max: number) =>
  typeof v === "string" && v.trim() && v.length <= max ? v : undefined;
const uuid = (v: unknown) => (typeof v === "string" && UUID.test(v) ? v : undefined);
const jour = (v: unknown) => (typeof v === "string" && JOUR.test(v) ? v : undefined);

// Une adresse modifiée à la main ne donne que des filtres valides ; les autres sont ignorés.
export function lireRecherche(s: Record<string, unknown>): RechercheJournal {
  const categorie = CATEGORIES_JOURNAL.find((c) => c.code === s["categorie"])?.code;
  const profil = (v: unknown) =>
    typeof v === "string" && v in PROFILS_JOURNAL ? (v as ProfilJournal) : undefined;
  const brut: RechercheJournal = {
    // L'API refuse une recherche de moins de 2 caractères : ignorée plutôt qu'une page en erreur.
    q: (texte(s["q"], 100)?.trim().length ?? 0) >= 2 ? texte(s["q"], 100) : undefined,
    categorie,
    action:
      typeof s["action"] === "string" && s["action"] in ACTIONS_JOURNAL ? s["action"] : undefined,
    profil_auteur: s["profil_auteur"] === SANS_AUTEUR ? SANS_AUTEUR : profil(s["profil_auteur"]),
    profil_concerne: profil(s["profil_concerne"]),
    dre: texte(s["dre"], 30),
    iesg: uuid(s["iesg"]),
    etablissement: uuid(s["etablissement"]),
    auteur: uuid(s["auteur"]),
    concerne: uuid(s["concerne"]),
    club: uuid(s["club"]),
    cible_type: texte(s["cible_type"], 30),
    // Un identifiant sans son type ne filtre rien de lisible : ignoré.
    cible_id: s["cible_type"] ? texte(s["cible_id"], 64) : undefined,
    depuis: jour(s["depuis"]),
    avant: jour(s["avant"]),
    page: Number(s["page"]) > 1 ? Math.floor(Number(s["page"])) : undefined,
    entree: uuid(s["entree"]),
  };
  return Object.fromEntries(
    Object.entries(brut).filter(([, v]) => v !== undefined),
  ) as RechercheJournal;
}

// Les paramètres envoyés à l'API : une catégorie devient la liste de ses actions.
export function parametresApi(r: RechercheJournal) {
  return {
    q: r.q,
    action: r.action ?? (r.categorie ? actionsDeCategorie(r.categorie) : undefined),
    profil_auteur: r.profil_auteur,
    profil_concerne: r.profil_concerne,
    dre: r.dre,
    iesg: r.iesg,
    etablissement: r.etablissement,
    auteur: r.auteur,
    concerne: r.concerne,
    club: r.club,
    cible_type: r.cible_type,
    cible_id: r.cible_id,
    // Les dates du formulaire sont des jours : « avant » inclut tout le jour choisi.
    depuis: r.depuis ? `${r.depuis}T00:00:00Z` : undefined,
    avant: r.avant ? `${r.avant}T23:59:59Z` : undefined,
    page: r.page,
  };
}

// Une ligne sans auteur : un traitement automatique, sauf l'opposition aux classements que la personne faisait
// elle-même avant la spec 079.
const PAR_SOI = new Set(["classements_masques", "classements_montres"]);
export const auteurSansNom = (action: string) =>
  PAR_SOI.has(action) ? "La personne elle-même" : "Automatique";
