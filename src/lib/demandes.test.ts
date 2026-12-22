import { describe, expect, it } from "vitest";

import type { AdminMoi } from "@/lib/api/client";

import { filesVisibles, lireRecherche, origine } from "./demandes";

const admin = (champs: Partial<AdminMoi>) =>
  ({ super_admin: false, perimetre_dre: null, droits: [], ...champs }) as AdminMoi;

describe("l'écran Demandes", () => {
  it("ne montre que les files dont le collaborateur a un droit", () => {
    expect(filesVisibles(admin({}))).toEqual([]);
    const retraits = admin({ droits: [{ module: "retraits", action: "approuver" }] });
    expect(filesVisibles(retraits).map((f) => f.code)).toEqual(["departs"]);
    expect(filesVisibles(admin({ super_admin: true })).map((f) => f.code)).toEqual([
      "suppressions",
      "departs",
    ]);
  });

  it("dit d'où vient chaque demande", () => {
    expect(origine({ par: "soi", demandeur: null })).toBe("Demandée par la personne elle-même");
    expect(origine({ par: "encadreur", demandeur: "Afi Koffi" })).toBe(
      "Demandée par Afi Koffi (encadrant)",
    );
    expect(origine({ par: "equipe", demandeur: null })).toBe("Demandée par l'équipe");
    expect(origine({ par: "automatique", demandeur: null })).toBe("Ouverte automatiquement");
  });

  it("ignore les filtres mal formés de l'adresse", () => {
    expect(lireRecherche({ file: "autre", etat: "perdue", page: "1", q: " " })).toEqual({
      file: undefined,
      etat: undefined,
      q: undefined,
      page: undefined,
    });
    expect(lireRecherche({ file: "departs", etat: "caduque", page: "3" })).toMatchObject({
      file: "departs",
      etat: "caduque",
      page: 3,
    });
  });
});
