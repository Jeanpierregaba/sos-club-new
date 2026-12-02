import { describe, expect, it } from "vitest";

import { dispositionSuivants, filtresPage, PAR_PAGE } from "./magazine";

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

  it("montre 1 ou 2 articles suivants en cartes fixes, et les fait défiler à partir de 3", () => {
    expect(dispositionSuivants(0)).toBe("aucun");
    expect(dispositionSuivants(1)).toBe("cartes");
    expect(dispositionSuivants(2)).toBe("cartes");
    expect(dispositionSuivants(3)).toBe("carrousel");
    expect(dispositionSuivants(6)).toBe("carrousel");
  });
});
