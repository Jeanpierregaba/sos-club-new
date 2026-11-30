import { describe, expect, it } from "vitest";

import { detailJournal, dureeLisible } from "@/lib/admin";

describe("dureeLisible", () => {
  it("écrit les secondes au dixième sous une minute", () => {
    expect(dureeLisible(45)).toBe("45 s");
    expect(dureeLisible(4.2)).toBe("4,2 s");
    expect(dureeLisible(0)).toBe("0 s");
    expect(dureeLisible(59.96)).toBe("1 min 00 s");
  });

  it("passe aux minutes, aux heures puis aux jours", () => {
    expect(dureeLisible(65)).toBe("1 min 05 s");
    expect(dureeLisible(2 * 3600 + 10 * 60)).toBe("2 h 10 min");
    expect(dureeLisible(3600)).toBe("1 h");
    expect(dureeLisible(3 * 86400 + 4 * 3600 + 59)).toBe("3 j 4 h");
    expect(dureeLisible(86400)).toBe("1 j");
  });

  it("montre un tiret sans durée", () => {
    expect(dureeLisible(null)).toBe("—");
    expect(dureeLisible(undefined)).toBe("—");
  });
});

describe("detailJournal", () => {
  it("écrit les textes, nombres et listes tels quels", () => {
    expect(detailJournal("national")).toBe("national");
    expect(detailJournal(44)).toBe("44");
    expect(detailJournal(["a", "b"])).toBe("a, b");
  });

  it("écrit un objet champ par champ, jamais « [object Object] »", () => {
    expect(
      detailJournal([
        { place: 1, pseudonyme: "Lion Agile", points: 705 },
        { place: 2, pseudonyme: "Baobab Futé", points: 660 },
      ]),
    ).toBe(
      "place : 1, pseudonyme : Lion Agile, points : 705 ; place : 2, pseudonyme : Baobab Futé, points : 660",
    );
    expect(detailJournal({ avant: null, nom_complet: "DRE Kara" })).toBe(
      "avant : —, nom complet : DRE Kara",
    );
  });

  it("sépare les objets imbriqués, et montre un tiret pour une liste ou un objet vide", () => {
    expect(
      detailJournal({ garde: { nom: "Lycée A", prefecture: null }, absorbe: { nom: "Lycée B" } }),
    ).toBe("garde : (nom : Lycée A, prefecture : —), absorbe : (nom : Lycée B)");
    expect(detailJournal({ description: "Atelier", axes: [] })).toBe(
      "description : Atelier, axes : —",
    );
    expect(detailJournal({ axes: ["sport", "genie"] })).toBe("axes : (sport, genie)");
    expect(detailJournal({})).toBe("—");
  });
});
