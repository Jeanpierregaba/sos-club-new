import type { EditionGenieAdmin, EditionGenieEntree, EtatInscriptionGenie } from "@/lib/api/client";

// Championnat Génie Imhotep (spec 068) : règles de la fiche officielle et libellés partagés par l'encadrant et l'admin.
// Les règles sont vérifiées par l'API : elles ne servent ici qu'à guider la saisie.
export const FICHE_GENIE = { titulaires: 6, remplacants: 6, encadrants: 3 } as const;

export const ETATS_INSCRIPTION: Record<EtatInscriptionGenie, { libelle: string; classe: string }> =
  {
    brouillon: { libelle: "Brouillon", classe: "bg-mist text-muted-foreground" },
    envoyee: { libelle: "Envoyée, en validation", classe: "bg-sun/30 text-ink" },
    validee: { libelle: "Validée", classe: "bg-primary/10 text-primary" },
    a_corriger: { libelle: "À corriger", classe: "bg-logo-red/10 text-logo-red" },
  };

export const ATTESTATION_GENIE =
  "Je certifie l'exactitude des informations et déclare adhérer au règlement officiel du Championnat national Génie Imhotep.";

const CLASSES: Record<string, string> = {
  "6e": "6e",
  "5e": "5e",
  "4e": "4e",
  "3e": "3e",
  "2nde": "2nde",
  "1re": "1re",
  tle: "Tle",
};
export const libelleClasse = (classe: string | null | undefined) =>
  classe ? (CLASSES[classe] ?? classe) : "—";

// La saisie d'une édition : les dates restent des chaînes « AAAA-MM-JJ », vides tant qu'elles ne sont pas choisies.
export type SaisieEdition = {
  numero: string;
  annee_scolaire: string;
  inscriptions_du: string;
  inscriptions_au: string;
  coup_envoi: string;
};

export const saisieVide = (numero: number): SaisieEdition => {
  const annee = new Date().getFullYear();
  return {
    numero: String(numero),
    annee_scolaire: `${annee}-${annee + 1}`,
    inscriptions_du: "",
    inscriptions_au: "",
    coup_envoi: "",
  };
};

export const saisieDe = (e: EditionGenieAdmin): SaisieEdition => ({
  numero: String(e.numero),
  annee_scolaire: e.annee_scolaire,
  inscriptions_du: e.inscriptions_du ?? "",
  inscriptions_au: e.inscriptions_au ?? "",
  coup_envoi: e.coup_envoi?.slice(0, 10) ?? "",
});

// Le coup d'envoi est un instant : à minuit UTC, l'heure de Lomé, le jour choisi.
export const entreeDe = (s: SaisieEdition): EditionGenieEntree => ({
  numero: Number(s.numero),
  annee_scolaire: s.annee_scolaire.trim(),
  inscriptions_du: s.inscriptions_du || null,
  inscriptions_au: s.inscriptions_au || null,
  coup_envoi: s.coup_envoi ? `${s.coup_envoi}T00:00:00Z` : null,
});
