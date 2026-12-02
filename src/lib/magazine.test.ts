import { describe, expect, it } from "vitest";

import { afficherCarrousel, filtresPage, PAR_PAGE } from "./magazine";

describe("magazine (spec 061)", () => {
  it("demande la une à part sur chaque page, pour que « Voir plus » ne répète aucun article", () => {
    expect(filtresPage(undefined, 1)).toEqual({
      axe: undefined,
      page: 1,
      taille: PAR_PAGE,
      une: true,
    });
    expect(filtresPage("genie-imhotep", 2)).toEqual({
      axe: "genie-imhotep",
      page: 2,
      taille: 12,
      une: true,
    });
  });

  it("ne fait défiler les articles de l'accueil qu'à partir de 3", () => {
    expect(afficherCarrousel(0)).toBe(false);
    expect(afficherCarrousel(2)).toBe(false);
    expect(afficherCarrousel(3)).toBe(true);
    expect(afficherCarrousel(6)).toBe(true);
  });
});
