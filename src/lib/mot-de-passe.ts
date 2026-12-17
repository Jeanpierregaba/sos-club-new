import type { RefinementCtx } from "zod";

// Un mot de passe affiché en clair devient un champ texte : sans ces attributs, le clavier du téléphone met une
// majuscule au début, corrige les mots ou ajoute une espace, et le mot de passe enregistré n'est plus celui que l'élève
// croit avoir tapé.
export const SAISIE_BRUTE = {
  autoCapitalize: "none",
  autoCorrect: "off",
  spellCheck: false,
} as const;

export const MOTS_DE_PASSE_DIFFERENTS = "Les deux mots de passe ne sont pas identiques.";

/** Vérifie, dans un schéma zod, que la confirmation reprend le mot de passe : l'erreur va sous la confirmation. */
export function memesMotsDePasse(
  valeurs: { motDePasse: string; confirmation: string },
  ctx: RefinementCtx,
): void {
  if (valeurs.motDePasse !== valeurs.confirmation) {
    ctx.addIssue({ code: "custom", path: ["confirmation"], message: MOTS_DE_PASSE_DIFFERENTS });
  }
}
