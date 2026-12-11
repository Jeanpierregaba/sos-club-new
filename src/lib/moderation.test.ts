import { describe, expect, it } from "vitest";

import { actionsRetire } from "@/lib/moderation";

const retire = {
  etat: "depublie" as const,
  brouillon_equipe: false,
  edition_possible: true,
  republication_possible: true,
  renvoi_possible: true,
};

describe("actionsRetire (spec 074)", () => {
  it("propose de modifier, republier et renvoyer un article retiré", () => {
    expect(actionsRetire(retire)).toEqual(["modifier", "republier", "renvoyer"]);
  });

  it("propose d'abandonner un brouillon de l'équipe", () => {
    expect(actionsRetire({ ...retire, brouillon_equipe: true })).toEqual([
      "modifier",
      "republier",
      "renvoyer",
      "abandonner",
    ]);
  });

  it("ne propose que la republication d'un commentaire retiré", () => {
    expect(actionsRetire({ ...retire, edition_possible: false, renvoi_possible: false })).toEqual([
      "republier",
    ]);
  });

  it("ne propose que le renvoi quand l'auteur retravaillait son contenu", () => {
    expect(
      actionsRetire({ ...retire, edition_possible: false, republication_possible: false }),
    ).toEqual(["renvoyer"]);
  });

  it("ne propose rien sans droit, ni sur un contenu qui n'est pas retiré", () => {
    expect(
      actionsRetire({
        ...retire,
        edition_possible: false,
        republication_possible: false,
        renvoi_possible: false,
      }),
    ).toEqual([]);
    expect(actionsRetire({ ...retire, etat: "publie" })).toEqual([]);
  });
});
