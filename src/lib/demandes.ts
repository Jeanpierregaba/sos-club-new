// L'écran « Demandes » de l'espace admin (spec 079) : suppressions de compte et départs d'un club.
import { peut } from "@/lib/admin";
import type { AdminMoi, DemandeLigne, FileDemandes } from "@/lib/api/client";

export const FILES_DEMANDES = [
  { code: "suppressions", libelle: "Suppressions de compte", module: "suppressions" },
  { code: "departs", libelle: "Départs d'un club", module: "retraits" },
] as const satisfies readonly { code: FileDemandes; libelle: string; module: string }[];

export const ETATS_DEMANDE = {
  en_cours: "En cours",
  validee: "Validées",
  refusee: "Refusées",
  annulee: "Retirées par la personne",
  caduque: "Devenues sans objet",
} as const;

// L'état d'une demande, sur sa ligne.
export const ETAT_DE_LA_DEMANDE = {
  en_cours: "En cours",
  validee: "Validée",
  refusee: "Refusée",
  annulee: "Retirée par la personne",
  caduque: "Devenue sans objet",
} as const;

export const TYPES_DEMANDE: Partial<Record<DemandeLigne["type"], string>> = {
  suppression: "Suppression du compte",
  retrait_affiliation: "Retrait du club",
  changement_etablissement: "Changement d'établissement",
};

export const PROFILS = { eleve: "Élève", encadreur: "Encadrant", admin: "Équipe" } as const;

// Les files qu'un collaborateur peut lire : « consulter » ou « approuver » sur leur module.
export const filesVisibles = (admin: AdminMoi) =>
  FILES_DEMANDES.filter(
    (f) => peut(admin, f.module, "consulter") || peut(admin, f.module, "approuver"),
  );

// D'où vient la demande, en une phrase.
export const origine = (d: Pick<DemandeLigne, "par" | "demandeur">) =>
  d.par === "soi"
    ? "Demandée par la personne elle-même"
    : d.par === "automatique"
      ? "Ouverte automatiquement"
      : `Demandée par ${d.demandeur ?? (d.par === "encadreur" ? "un encadrant" : "l'équipe")}${
          d.demandeur ? (d.par === "encadreur" ? " (encadrant)" : " (équipe)") : ""
        }`;

export type RechercheDemandes = {
  file?: FileDemandes | undefined;
  etat?: keyof typeof ETATS_DEMANDE | undefined;
  q?: string | undefined;
  page?: number | undefined;
};

export function lireRecherche(s: Record<string, unknown>): RechercheDemandes {
  const page = Number(s["page"]);
  return {
    file: FILES_DEMANDES.find((f) => f.code === s["file"])?.code,
    etat:
      typeof s["etat"] === "string" && Object.hasOwn(ETATS_DEMANDE, s["etat"])
        ? (s["etat"] as keyof typeof ETATS_DEMANDE)
        : undefined,
    q: typeof s["q"] === "string" && s["q"].trim() && s["q"].length <= 100 ? s["q"] : undefined,
    page: Number.isInteger(page) && page > 1 && page <= 10_000 ? page : undefined,
  };
}
