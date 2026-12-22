import { describe, expect, it } from "vitest";

import { lireRecherche, nomComplet, parametresApi } from "./classement-gestion";

describe("les filtres du module Classement", () => {
  it("gardent les filtres de l'onglet ouvert et ignorent ceux qui sont mal formés", () => {
    const r = lireRecherche({
      categorie: "clubs",
      etat: "sorti",
      cause: "inconnue",
      pmin: "10",
      rmax: "0",
      iesg: "pas-un-uuid",
      inverse: "true",
      type: "baisse_points",
      page: "1",
    });

    expect(r).toMatchObject({ categorie: "clubs", etat: ["sorti"], pmin: 10, inverse: true });
    expect(r.cause).toBeUndefined();
    expect(r.rmax).toBeUndefined();
    expect(r.iesg).toBeUndefined();
    // Le type ne vaut que dans « À valider », et la première page ne s'écrit pas.
    expect(r.type).toBeUndefined();
    expect(r.page).toBeUndefined();
  });

  it("n'envoient à l'API que les paramètres de l'onglet", () => {
    const r = lireRecherche({
      onglet: "a_valider",
      type: "sortie_classement",
      etat: "sorti",
      du: "2026-02-31",
    });

    expect(parametresApi(r)).toEqual({
      recherche: undefined,
      type: ["sortie_classement"],
      cause: undefined,
      du: undefined,
      au: undefined,
      page: undefined,
    });
  });

  it("acceptent plusieurs valeurs, sans doublon ni valeur inconnue, et les dates du classement", () => {
    const r = lireRecherche({
      etat: ["classe", "masque", "classe", "inconnu"],
      dre: ["MARITIME", "PLATEAUX"],
      cause: [],
      du: "2026-09-01",
      au: "2026-12-31",
    });

    expect(r.etat).toEqual(["classe", "masque"]);
    expect(r.cause).toBeUndefined();
    expect(parametresApi(r)).toMatchObject({
      etat: ["classe", "masque"],
      dre: ["MARITIME", "PLATEAUX"],
      du: "2026-09-01",
      au: "2026-12-31",
    });
  });

  it("laissent tomber une fin avant le début", () => {
    expect(lireRecherche({ du: "2026-12-01", au: "2026-01-01" })).toMatchObject({
      du: "2026-12-01",
      au: undefined,
    });
  });

  it("montrent le pseudonyme d'un élève avant son nom complet", () => {
    expect(nomComplet({ prenom: "Ama", nom: "Mensah", pseudonyme: "Ama du Golfe" })).toBe(
      "Ama du Golfe (Ama Mensah)",
    );
    expect(nomComplet({ prenom: "Kofi", nom: "Agbo", pseudonyme: null })).toBe("Kofi Agbo");
  });
});
