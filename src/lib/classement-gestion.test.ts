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

    expect(r).toMatchObject({ categorie: "clubs", etat: "sorti", pmin: 10, inverse: true });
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
      type: "sortie_classement",
      cause: undefined,
      du: undefined,
      au: undefined,
      page: undefined,
    });
  });

  it("montrent le pseudonyme d'un élève avant son nom complet", () => {
    expect(nomComplet({ prenom: "Ama", nom: "Mensah", pseudonyme: "Ama du Golfe" })).toBe(
      "Ama du Golfe (Ama Mensah)",
    );
    expect(nomComplet({ prenom: "Kofi", nom: "Agbo", pseudonyme: null })).toBe("Kofi Agbo");
  });
});
