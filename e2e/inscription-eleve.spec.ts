import { expect, test } from "@playwright/test";

// Inscription d'un élève : le « Suivant » de l'étape « Famille » ouvre l'étape « Club » sans soumettre le
// formulaire. Le bouton qui le remplace (« Créer mon compte ») ne doit pas hériter du clic : sans cela, l'étape 4
// s'ouvrait avec toutes ses erreurs en rouge. Un vrai clic du navigateur est nécessaire pour le voir (jsdom non).
test("le dernier « Suivant » ouvre l'étape « Club » sans erreur", async ({ page }) => {
  await page.goto("/inscription?profil=eleve");
  const form = page.locator("form");
  const suivant = page.getByRole("button", { name: "Suivant" });

  await form.locator("[name=prenom]").fill("Ama");
  await form.locator("[name=nom]").fill("Essai");
  await form.locator("[name=pseudonyme]").fill("Pomme Vive");
  await form.locator("select[name=classe]").selectOption({ label: "2nde" });
  await form.locator("input[type=search]").pressSequentially("Lycée", { delay: 30 });
  await form.locator("fieldset li button").first().click();
  await form.locator("[name=identifiant]").fill("ama.essai");
  await form.locator("[name=motDePasse]").fill("un mot de passe");
  // Une confirmation différente bloque la première étape, avec le message sous la confirmation.
  await form.locator("[name=confirmation]").fill("un mot de pase");
  await suivant.click();
  await expect(page.getByText("Les deux mots de passe ne sont pas identiques.")).toBeVisible();
  await expect(form.locator("[name='fiche.commune']")).toBeHidden();
  await form.locator("[name=confirmation]").fill("un mot de passe");
  await suivant.click();

  await form.locator("[name='fiche.commune']").fill("Golfe 1");
  await form.locator("select[name='fiche.sexe']").selectOption({ index: 1 });
  await form.locator("[name='fiche.dateNaissance']").fill("2010-03-14");
  await form.locator("[name='fiche.lieuNaissance']").fill("Lomé");
  await suivant.click();

  await form.locator("[name='fiche.responsableNom']").fill("Kossi Essai");
  await form.locator("[name='fiche.responsableTelephone']").fill("90 00 00 21");
  await suivant.click();

  await expect(page.getByRole("button", { name: "Créer mon compte" })).toBeVisible();
  await expect(page.getByText("Axe(s) choisi(s)")).toBeVisible();
  await expect(page.locator("[aria-invalid=true]")).toHaveCount(0);
  await expect(page).toHaveURL(/\/inscription\?profil=eleve$/);
});
