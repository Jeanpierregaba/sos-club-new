import { describe, expect, it } from "vitest";

import { actionsRessource, estCategorie, tailleLisible, telechargements } from "./bibliotheque";

describe("bibliothèque", () => {
  it("écrit la taille d'un fichier en Ko ou en Mo", () => {
    expect(tailleLisible(512_000)).toBe("500 Ko");
    expect(tailleLisible(200)).toBe("1 Ko");
    expect(tailleLisible(4_404_019)).toBe("4,2 Mo");
    expect(tailleLisible(20 * 1024 * 1024)).toBe("20 Mo");
  });

  it("accorde le nombre de téléchargements", () => {
    expect(telechargements(0)).toBe("0 téléchargement");
    expect(telechargements(1)).toBe("1 téléchargement");
    expect(telechargements(1234).replace(/\s/g, " ")).toBe("1 234 téléchargements");
  });

  it("reconnaît une catégorie de l'API", () => {
    expect(estCategorie("magazine")).toBe(true);
    expect(estCategorie("video")).toBe(false);
    expect(estCategorie(undefined)).toBe(false);
    // Les noms hérités d'un objet ne sont pas des catégories.
    expect(estCategorie("constructor")).toBe(false);
    expect(estCategorie("toString")).toBe(false);
  });

  it("n'offre « Publier » sur un brouillon qu'à qui a le droit de publier (spec 073)", () => {
    const tous = { modifier: true, depublier: true };
    const brouillon = { etat: "brouillon" as const, deja_publiee: false };
    expect(actionsRessource({ ...brouillon, peut_publier: true }, tous)).toEqual([
      "infos",
      "publier",
      "supprimer",
    ]);
    expect(actionsRessource({ ...brouillon, peut_publier: false }, tous)).toEqual([
      "infos",
      "supprimer",
    ]);
    // Un brouillon déjà publié une fois ne se supprime plus.
    expect(
      actionsRessource({ etat: "brouillon", deja_publiee: true, peut_publier: true }, tous),
    ).toEqual(["infos", "publier"]);
  });

  it("ne reprend en brouillon qu'une ressource dépubliée, avec le droit de modifier", () => {
    const depubliee = { etat: "depublie" as const, deja_publiee: true, peut_publier: true };
    expect(actionsRessource(depubliee, { modifier: true, depublier: false })).toEqual([
      "reprendre",
    ]);
    expect(actionsRessource(depubliee, { modifier: false, depublier: true })).toEqual([]);
    const publiee = { etat: "publie" as const, deja_publiee: true, peut_publier: true };
    expect(actionsRessource(publiee, { modifier: true, depublier: true })).toEqual(["depublier"]);
    expect(actionsRessource(publiee, { modifier: true, depublier: false })).toEqual([]);
  });
});
