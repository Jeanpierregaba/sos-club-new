import { expect, test } from "@playwright/test";

import { COMPTES, seConnecter } from "./comptes";

// Spec 070 : la fiche d'un club montre ses encadrants à tous, et ses membres au seul cercle du club (ADR-0022).
// Les comptes de `app.seed_e2e` : e2e.eleve (Ama Test) est membre confirmé du club de son établissement, où
// e2e.encadrant (Kafui Test) est rattaché.
test("un élève voit les membres de son club, un visiteur seulement ses encadrants", async ({
  page,
  browser,
}) => {
  await seConnecter(page, COMPTES.eleve);
  await page.goto("/mon-club");
  await page.getByRole("link", { name: /Voir la fiche du club/ }).click();
  await expect(page).toHaveURL(/\/clubs\/[0-9a-f-]{36}$/);
  const adresse = page.url();

  const membres = page.getByRole("region", { name: "Membres et bureau" });
  await expect(membres.getByText("Ama Test")).toBeVisible();
  await expect(membres.getByText("2nde")).toBeVisible();
  await expect(page.getByText("Kafui Test")).toBeVisible();

  const anonyme = await browser.newContext();
  try {
    const visiteur = await anonyme.newPage();
    await visiteur.goto(adresse);
    await expect(visiteur.getByText("Kafui Test")).toBeVisible();
    await expect(visiteur.getByText(/Connecte-toi pour voir ses membres/)).toBeVisible();
    await expect(visiteur.getByText("Ama Test")).toHaveCount(0);
  } finally {
    await anonyme.close();
  }
});
