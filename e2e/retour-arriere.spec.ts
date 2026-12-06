import { expect, test } from "@playwright/test";

import { COMPTES, lienDeCompte, remplirConnexion, seConnecter } from "./comptes";

// Parcours 4 et 5 (spec 066) : retour arrière et déconnexion, pensés pour un téléphone partagé.
test.describe("Retour arrière et déconnexion", () => {
  test("après connexion, « Précédent » ne ramène pas sur le formulaire", async ({ page }) => {
    await page.goto("/");
    await page.goto("/connexion");
    await remplirConnexion(page, COMPTES.eleve);
    await expect(page).toHaveURL(/\/mon-espace$/);
    await page.goBack();
    await expect(page).not.toHaveURL(/\/connexion/);
  });

  test("après déconnexion, « Précédent » ne réaffiche pas l'espace", async ({ page }) => {
    await page.goto("/");
    await seConnecter(page, COMPTES.eleve);
    await expect(page.getByRole("heading", { name: /Salut/ })).toBeVisible();
    await page.getByRole("button", { name: "Me déconnecter" }).click();
    await expect(page).not.toHaveURL(/\/mon-espace/);

    await page.goBack();
    await expect(page.getByRole("heading", { name: /Salut/ })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Me déconnecter" })).toHaveCount(0);
  });

  test("après déconnexion, l'en-tête propose de se connecter et la garde revient", async ({
    page,
  }) => {
    await seConnecter(page, COMPTES.visiteur);
    await page.getByRole("button", { name: "Me déconnecter" }).click();
    await expect(page).not.toHaveURL(/\/mon-espace/);

    await page.goto("/");
    await expect(await lienDeCompte(page, "Se connecter")).toBeVisible();
    await page.goto("/mon-espace");
    await expect(page).toHaveURL(/\/connexion\?redirection=/);
  });
});
