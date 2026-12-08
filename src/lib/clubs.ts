// Aides d'affichage des clubs (specs 019 et 033) : statuts, axes et rattachement à un établissement.
import type {
  AxePublic,
  CarteEtablissement,
  ClubPublic,
  MembreFiche,
  Poste,
  RegionScolaire,
  StatutClub,
} from "@/lib/api/client";
import { formatDeLaLangue, LANGUE_DE_BASE, langueCourante } from "@/lib/langues";
import { m } from "@/paraglide/messages.js";

// Sur la carte, un établissement sans club ne doit plus passer pour un club.
export const libelleSansClub = () => m.clubs_sans_club();

type Pastille = { readonly libelle: string; classe: string };

// Le libellé est lu à l'affichage, dans la langue de la page (spec 052).
const pastille = (libelle: () => string, classe: string): Pastille => ({
  get libelle() {
    return libelle();
  },
  classe,
});

// Statuts calculés par l'API (spec 033, ADR-0011).
export const STATUTS_CLUB: Record<StatutClub, Pastille> = {
  en_constitution: pastille(m.clubs_statut_en_constitution, "bg-sun/30 text-ink"),
  actif: pastille(m.clubs_statut_actif, "bg-primary/10 text-primary"),
  en_regularisation: pastille(m.clubs_statut_en_regularisation, "bg-sun/60 text-ink"),
  suspendu: pastille(m.clubs_statut_suspendu, "bg-logo-red/10 text-logo-red"),
};

// Le statut public d'un établissement sur la carte : une régularisation s'y montre « actif ».
export const STATUTS_CARTE: Record<CarteEtablissement["statut"], Pastille> = {
  reference: pastille(m.clubs_statut_reference, "bg-mist text-muted-foreground"),
  en_constitution: STATUTS_CLUB.en_constitution,
  actif: STATUTS_CLUB.actif,
  suspendu: STATUTS_CLUB.suspendu,
};

// Les seuils d'activation (spec 033) : l'API les renvoie aussi, ces valeurs servent aux textes.
export const SEUIL_ENCADREURS = 3;
export const SEUIL_ELEVES = 21;

// Un seul club actif par établissement : l'index suffit à savoir si un établissement en a un.
export function clubsParEtablissement(clubs: ClubPublic[]): Map<string, ClubPublic> {
  return new Map(clubs.map((club) => [club.etablissement.id, club]));
}

export function libellesDesAxes(axes: AxePublic[]): Map<string, string> {
  return new Map(axes.map((axe) => [axe.code, axe.libelle]));
}

// « sante-environnement » devient son libellé du référentiel ; un code inconnu reste lisible tel quel.
export function libelleAxes(codes: string[], libelles: Map<string, string>): string {
  return codes.map((code) => libelles.get(code) ?? code).join(" · ");
}

// Les 5 régions du Togo, du sud au nord (spec 033) : le niveau au-dessus des DRE.
export const REGIONS_SCOLAIRES: { code: RegionScolaire; nom: string }[] = [
  { code: "maritime", nom: "Maritime" },
  { code: "plateaux", nom: "Plateaux" },
  { code: "centrale", nom: "Centrale" },
  { code: "kara", nom: "Kara" },
  { code: "savanes", nom: "Savanes" },
];

export const nomRegion = (code: RegionScolaire) =>
  REGIONS_SCOLAIRES.find((r) => r.code === code)?.nom ?? code;

// Les postes du bureau (spec 053), dans l'ordre d'affichage. Espaces connectés seulement : en français.
export const POSTES: { code: Poste; nom: string }[] = [
  { code: "vice_president", nom: "Vice-président" },
  { code: "secretaire", nom: "Secrétaire" },
  { code: "secretaire_adjoint", nom: "Secrétaire adjoint" },
  { code: "tresorier", nom: "Trésorier" },
  { code: "tresorier_adjoint", nom: "Trésorier adjoint" },
  { code: "communication", nom: "Chargé de communication" },
  { code: "organisation", nom: "Chargé de l'organisation" },
];

export const nomPoste = (code: Poste) => POSTES.find((p) => p.code === code)?.nom ?? code;

// Un score de club se compte en demi-points (ADR-0012). Même rendu côté serveur et navigateur en français, comme
// `points()` de `bareme.ts` (spec 070).
export const pointsDuClub = (n: number) => {
  if (langueCourante() !== LANGUE_DE_BASE) {
    return n.toLocaleString(formatDeLaLangue(), { maximumFractionDigits: 1 });
  }
  const entier = Math.floor(n);
  const texte = String(entier).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f");
  return n - entier >= 0.5 ? `${texte},5` : texte;
};

/** Le bureau sur la fiche du club : le président d'abord, puis les postes dans l'ordre (specs 053 et 070). */
export function bureau(membres: MembreFiche[]) {
  const rang = (membre: MembreFiche) =>
    membre.president ? -1 : POSTES.findIndex((p) => p.code === membre.poste);
  return membres.filter((x) => x.president || x.poste).sort((a, b) => rang(a) - rang(b));
}
