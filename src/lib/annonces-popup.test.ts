import { afterEach, describe, expect, it } from "vitest";

import { dejaVue, lienInterne, noterVue, popupPermis } from "./annonces-popup";

afterEach(() => window.sessionStorage.clear());

describe("annonces en popup (spec 069)", () => {
  it("ne s'affiche ni dans l'admin ni sur les pages de connexion, de compte ou qui remplacent le site", () => {
    for (const chemin of [
      "/admin",
      "/admin/annonces",
      "/connexion",
      "/inscription",
      "/activation/abc",
      "/mot-de-passe-oublie",
      "/mot-de-passe/jeton",
      "/courriel/confirmer",
      "/maintenance",
      "/site-officiel",
    ]) {
      expect(popupPermis(chemin), chemin).toBe(false);
    }
    for (const chemin of [
      "/",
      "/agenda",
      "/mon-espace",
      "/administration-scolaire",
      "/connexions",
    ]) {
      expect(popupPermis(chemin), chemin).toBe(true);
    }
  });

  it("une fois par visite : la version fermée est retenue, une nouvelle version revient", () => {
    const annonce = { id: "a1", version: 1 };
    expect(dejaVue(annonce)).toBe(false);
    noterVue(annonce);
    expect(dejaVue(annonce)).toBe(true);
    expect(dejaVue({ id: "a1", version: 2 })).toBe(false);
    expect(dejaVue({ id: "a2", version: 1 })).toBe(false);
  });

  it("un lien n'est interne que s'il reste sur le site", () => {
    expect(lienInterne("/agenda")).toBe(true);
    expect(lienInterne("/en/articles?page=2")).toBe(true);
    for (const lien of ["//exemple.tg", "/\\exemple.tg", "https://exemple.tg", "agenda"]) {
      expect(lienInterne(lien), lien).toBe(false);
    }
  });
});
