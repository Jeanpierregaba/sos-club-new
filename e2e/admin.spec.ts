import { expect, test } from "@playwright/test";

import { admin, COMPTES, remplirConnexion, seConnecter } from "./comptes";

// Parcours 6 (spec 066) : l'espace admin reste fermé à qui n'y a pas droit, et sans double authentification validée.
test.describe("Accès à l'admin", () => {
  test("un élève qui ouvre /admin est renvoyé à son espace", async ({ page }) => {
    await seConnecter(page, COMPTES.eleve);
    await page.goto("/admin");
    await expect(page).toHaveURL(/\/mon-espace$/);
  });

  test("sans session, /admin mène à la connexion", async ({ page }) => {
    await page.goto("/admin");
    await expect(page).toHaveURL(/\/connexion\?redirection=/);
  });

  test("mot de passe sans code : aucun écran protégé", async ({ page }, info) => {
    await page.goto("/connexion");
    await remplirConnexion(page, admin(info));
    await expect(
      page.getByLabel("Code à 6 chiffres de ton application d'authentification"),
    ).toBeVisible();

    await page.goto("/admin");
    await expect(page).toHaveURL(/\/connexion/);
    await expect(page.getByRole("button", { name: "Me déconnecter" })).toHaveCount(0);
  });
});
