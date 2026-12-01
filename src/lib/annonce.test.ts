import { describe, expect, it } from "vitest";

import { redirectionAnnonce } from "./annonce";

const OFFICIEL = "https://clubsante.org";

describe("redirectionAnnonce", () => {
  it("remplace chaque page, celle de maintenance comprise", () => {
    for (const page of [
      "/",
      "/jeux",
      "/jeux/",
      "/inscription",
      "/mon-espace",
      "/admin",
      "/maintenance",
    ])
      expect(redirectionAnnonce(page, OFFICIEL), page).toBe("/site-officiel");
  });

  it("laisse l'annonce et les pages de connexion, sans boucle", () => {
    for (const page of [
      "/site-officiel",
      "/site-officiel/",
      "/connexion",
      "/activation",
      "/mot-de-passe-oublie",
      "/mot-de-passe/nouveau",
      "/courriel/confirmer",
    ])
      expect(redirectionAnnonce(page, OFFICIEL), page).toBeNull();
  });

  it("ne change rien quand l'annonce ne s'applique pas, sauf sur sa propre page", () => {
    for (const aucune of [null, undefined]) {
      expect(redirectionAnnonce("/jeux", aucune)).toBeNull();
      expect(redirectionAnnonce("/maintenance", aucune)).toBeNull();
      expect(redirectionAnnonce("/site-officiel", aucune)).toBe("/");
    }
  });
});
