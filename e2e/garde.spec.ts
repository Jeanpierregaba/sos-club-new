import { expect, test } from "@playwright/test";

import { COMPTES, remplirConnexion } from "./comptes";

// Parcours 1 (spec 066) : une page connectée renvoie à la connexion, puis revient où l'on allait.
test.describe("Garde des pages connectées", () => {
  for (const page of ["/mon-espace", "/mes-commentaires", "/notifications"]) {
    test(`${page} sans session mène à la connexion`, async ({ page: onglet }) => {
      await onglet.goto(page);
      await expect(onglet).toHaveURL(/\/connexion\?redirection=/);
      await expect(onglet.getByRole("button", { name: "Me connecter" })).toBeVisible();
    });
  }

  test("une fois connecté, on revient sur la page demandée", async ({ page }) => {
    await page.goto("/mes-commentaires");
    await expect(page).toHaveURL(/\/connexion/);
    await remplirConnexion(page, COMPTES.eleve);
    await expect(page).toHaveURL(/\/mes-commentaires$/);
  });

  test("la redirection ne mène jamais hors du site", async ({ page }) => {
    await page.goto("/connexion?redirection=https://exemple.invalid/piege");
    await remplirConnexion(page, COMPTES.eleve);
    await expect(page).toHaveURL(/\/mon-espace$/);
  });
});
