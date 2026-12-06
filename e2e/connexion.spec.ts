import { expect, test } from "@playwright/test";

import { admin, COMPTES, lienDeCompte, motDePasse, remplirConnexion, saisirCode } from "./comptes";

// Parcours 2 et 3 (spec 066) : chaque profil arrive sur son espace ; les erreurs sont claires et ne disent rien de
// l'existence d'un compte.
test.describe("Connexion de chaque profil", () => {
  test("élève", async ({ page }) => {
    await page.goto("/connexion");
    await remplirConnexion(page, COMPTES.eleve);
    await expect(page).toHaveURL(/\/mon-espace$/);
    await expect(page.getByRole("heading", { name: /Salut/ })).toBeVisible();
    await page.goto("/");
    await expect(await lienDeCompte(page, "Mon espace")).toBeVisible();
    await expect(page.getByRole("link", { name: "Se connecter", exact: true })).toHaveCount(0);
  });

  test("encadrant vérifié", async ({ page }) => {
    await page.goto("/connexion");
    await remplirConnexion(page, COMPTES.encadrant);
    await expect(page).toHaveURL(/\/mon-espace$/);
    await expect(page.getByRole("heading", { name: /Salut/ })).toBeVisible();
    await expect(page.getByText("Ton inscription est en cours de vérification.")).toHaveCount(0);
  });

  test("visiteur confirmé", async ({ page }) => {
    await page.goto("/connexion");
    await remplirConnexion(page, COMPTES.visiteur);
    await expect(page).toHaveURL(/\/mon-espace$/);
    await expect(page.getByRole("heading", { name: /Teste tes connaissances/ })).toBeVisible();
  });

  test("collaborateur avec double authentification", async ({ page }, info) => {
    await page.goto("/connexion");
    await remplirConnexion(page, admin(info));
    await saisirCode(page, info);
    await expect(page).toHaveURL(/\/admin/);
    await expect(page.getByRole("heading", { name: /Bonjour/ })).toBeVisible();
  });
});

test.describe("Erreurs de connexion", () => {
  test("un mauvais mot de passe : message clair, identique pour un compte inconnu", async ({
    page,
  }) => {
    await page.goto("/connexion");
    await remplirConnexion(page, COMPTES.eleve, `${motDePasse()}-faux`);
    const message = page.getByText("Identifiant ou mot de passe incorrect");
    await expect(message).toBeVisible();
    await expect(page).toHaveURL(/\/connexion/);

    await remplirConnexion(page, "e2e.inconnu", motDePasse());
    await expect(message).toBeVisible();
  });

  test("un compte suspendu est refusé", async ({ page }) => {
    await page.goto("/connexion");
    await remplirConnexion(page, COMPTES.suspendu);
    await expect(page.getByText(/Ce compte est suspendu/)).toBeVisible();
    await expect(page).toHaveURL(/\/connexion/);
  });

  test("un encadrant non vérifié voit que sa demande est en cours", async ({ page }) => {
    await page.goto("/connexion");
    await remplirConnexion(page, COMPTES.attente);
    await expect(page).toHaveURL(/\/mon-espace$/);
    await expect(page.getByText("Ton inscription est en cours de vérification.")).toBeVisible();
  });
});
