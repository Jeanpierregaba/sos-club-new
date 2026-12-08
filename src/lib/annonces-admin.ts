// Gestion des annonces en popup (spec 069) : les dates se saisissent et s'affichent à l'heure de Lomé (UTC).
import { FUSEAU, versSaisie } from "@/lib/agenda";
import type { AnnonceAdmin, EntreeAnnonce } from "@/lib/api/client";

export type SaisieAnnonce = {
  titre: string;
  texte_alternatif: string;
  lien: string;
  // Valeurs d'un <input type="datetime-local">, heure de Lomé, à la minute.
  debut: string;
  fin: string;
};

export function saisieVide(maintenant = new Date()): SaisieAnnonce {
  const debut = maintenant.toISOString();
  const fin = new Date(maintenant.getTime() + 7 * 24 * 3600 * 1000).toISOString();
  return {
    titre: "",
    texte_alternatif: "",
    lien: "",
    debut: versSaisie(debut),
    fin: versSaisie(fin),
  };
}

export const saisieDe = (a: AnnonceAdmin): SaisieAnnonce => ({
  titre: a.titre,
  texte_alternatif: a.texte_alternatif,
  lien: a.lien ?? "",
  debut: versSaisie(a.debut),
  fin: versSaisie(a.fin),
});

// Une heure saisie à Lomé, datée en UTC pour l'API. Une date que l'on n'a pas touchée garde sa valeur exacte : la
// saisie s'arrête à la minute, et une annonce arrêtée peu après son début aurait sinon un début égal à sa fin.
function enUtc(saisie: string, exacte?: string): string {
  if (exacte && versSaisie(exacte) === saisie) return exacte;
  return saisie ? `${saisie}:00Z` : saisie;
}

export const champsDe = (s: SaisieAnnonce, origine?: AnnonceAdmin): EntreeAnnonce => ({
  titre: s.titre,
  texte_alternatif: s.texte_alternatif,
  lien: s.lien.trim() || null,
  debut: enUtc(s.debut, origine?.debut),
  fin: enUtc(s.fin, origine?.fin),
});

export const heureLome = (iso: string) =>
  new Date(iso).toLocaleString("fr-FR", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: FUSEAU,
  });

export const ETATS_ANNONCE: Record<AnnonceAdmin["etat"], { libelle: string; classe: string }> = {
  programmee: { libelle: "Programmée", classe: "bg-sun/30 text-ink" },
  en_cours: { libelle: "En cours", classe: "bg-primary/15 text-primary" },
  terminee: { libelle: "Terminée", classe: "bg-muted text-muted-foreground" },
};
