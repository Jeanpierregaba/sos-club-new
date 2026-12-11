import type { ApercuModeration } from "@/lib/api/client";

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
