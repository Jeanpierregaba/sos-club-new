import { expect, type Page, test, type TestInfo } from "@playwright/test";

import { adminJournal, remplirConnexion, saisirCode } from "./comptes";

// Spec 076 : le journal d'audit se filtre, se cherche, et chaque ligne ouvre sa fiche, sur téléphone comme sur ordinateur.
async function ouvrirLeJournal(page: Page, info: TestInfo) {
  await page.goto("/connexion");
  await remplirConnexion(page, adminJournal(info));
  await saisirCode(page, info);
  await expect(page).toHaveURL(/\/admin/);
  await page.goto("/admin/journal");
  await expect(page.getByRole("heading", { name: /Journal/ })).toBeVisible();
}

// Les captures servent à relire la page à l'œil : seulement si E2E_CAPTURES donne un dossier.
async function capturer(page: Page, info: TestInfo, nom: string) {
  const dossier = process.env["E2E_CAPTURES"];
  if (dossier)
    await page.screenshot({
      path: `${dossier}/journal-${info.project.name}-${nom}.png`,
      fullPage: true,
    });
}

test("chercher, filtrer, ouvrir la fiche d'une opération, et les cas sans résultat", async ({
  page,
}, info) => {
  await ouvrirLeJournal(page, info);
  const moi = adminJournal(info);

  const recherche = page.getByLabel("Rechercher dans le journal");
  await recherche.fill(moi);
  await recherche.press("Enter");
  await expect(page).toHaveURL(new RegExp(`q=${moi.replaceAll(".", "\\.")}`));
  const pastilles = page.getByRole("list", { name: "Filtres actifs" });
  await expect(pastilles).toContainText(`« ${moi} »`);

  // Sur un téléphone, les filtres sont repliés sous un bouton.
  const replier = page.getByRole("button", { name: /^Filtres/ });
  if (await replier.isVisible()) await replier.click();
  await page.getByLabel("Profil de l'auteur").selectOption("admin");
  await expect(page).toHaveURL(/profil_auteur=admin/);
  await expect(pastilles).toContainText("Auteur : Collaborateur");

  // Sa propre connexion, à l'instant : la ligne la plus récente.
  const ligne = page.getByRole("row", { name: /Connexion.*voir le détail/ }).first();
  await expect(ligne).toBeVisible();
  await expect(ligne).toContainText(moi);
  await capturer(page, info, "liste");

  // La date, pas le nom de l'auteur : un clic sur le nom filtre sur ses opérations.
  await ligne.getByRole("cell").first().click();
  const fiche = page.getByRole("dialog");
  await expect(fiche.getByRole("heading", { name: "Connexion" })).toBeVisible();
  await expect(page).toHaveURL(/entree=[0-9a-f-]{36}/);
  await expect(fiche).toContainText("Comptes et connexions");
  // Un super-administrateur voit l'adresse réseau.
  await expect(fiche).toContainText("Adresse réseau");
  // La fiche glisse depuis la droite (500 ms) : la capture attend qu'elle soit en place.
  await page.waitForTimeout(600);
  await capturer(page, info, "fiche");

  // La fiche se ferme au clavier, rend la main à sa ligne, et la liste reste filtrée.
  const ouvrir = ligne.getByRole("button", { name: "Connexion : voir le détail" });
  await page.keyboard.press("Escape");
  await expect(fiche).toBeHidden();
  await expect(page).not.toHaveURL(/entree=/);
  await expect(page).toHaveURL(/profil_auteur=admin/);
  await expect(ouvrir).toBeFocused();

  // Au clavier aussi, une ligne s'ouvre ; « Toutes ses opérations » filtre sur son auteur.
  await page.keyboard.press("Enter");
  await fiche.getByRole("button", { name: "Toutes ses opérations" }).click();
  await expect(fiche).toBeHidden();
  await expect(page).toHaveURL(/auteur=[0-9a-f-]{36}/);
  await expect(pastilles).toContainText(`Opérations de Sena Test (${moi})`);

  await pastilles.getByRole("button", { name: "Tout effacer" }).click();
  await expect(pastilles).toBeHidden();
  await expect(recherche).toHaveValue("");

  // Une seule connexion par test : un code TOTP ne resert pas dans la même fenêtre de 30 s.
  await page.goto("/admin/journal?entree=00000000-0000-4000-8000-000000000000");
  await expect(page.getByRole("dialog")).toContainText("Cette opération n'existe pas.");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(page).not.toHaveURL(/entree=/);

  await recherche.fill("zzz-aucune-operation");
  await recherche.press("Enter");
  await expect(page.getByText("Aucune opération pour ces filtres.")).toBeVisible();
});
