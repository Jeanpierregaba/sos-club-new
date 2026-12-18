import { expect, type Page, type TestInfo } from "@playwright/test";

import { codeTotp } from "./totp";

// Comptes créés par `app.seed_e2e` à chaque exécution (spec 066) : un seul mot de passe généré, jamais versionné.
export const COMPTES = {
  eleve: "e2e.eleve",
  suspendu: "e2e.suspendu",
  encadrant: "e2e.encadrant",
  attente: "e2e.attente",
  visiteur: "e2e.visiteur@exemple.tg",
} as const;

export function motDePasse(): string {
  const valeur = process.env["E2E_MOT_DE_PASSE"];
  if (!valeur) throw new Error("E2E_MOT_DE_PASSE manque : lance la suite avec `npm run e2e`.");
  return valeur;
}

// Un super-administrateur par projet : un code TOTP ne sert qu'une fois par compte.
export function admin(info: TestInfo): string {
  return `e2e.admin.${info.project.name}`;
}

// Le super-administrateur des parcours du journal d'audit (spec 076), connecté dans un autre fichier.
export function adminJournal(info: TestInfo): string {
  return `e2e.journal.${info.project.name}`;
}

export async function remplirConnexion(page: Page, identifiant: string, mdp = motDePasse()) {
  await page.getByLabel("Identifiant ou email").fill(identifiant);
  await page.getByLabel("Mot de passe", { exact: true }).fill(mdp);
  await page.getByRole("button", { name: "Me connecter" }).click();
}

export async function seConnecter(page: Page, identifiant: string) {
  await page.goto("/connexion");
  await remplirConnexion(page, identifiant);
  await expect(page).toHaveURL(/\/mon-espace/);
}

export async function saisirCode(page: Page, info: TestInfo) {
  const secret = process.env["E2E_SECRET_TOTP"];
  if (!secret) throw new Error("E2E_SECRET_TOTP manque.");
  // Une nouvelle tentative peut tomber dans la même fenêtre de 30 s que la précédente, dont le code est déjà
  // consommé : on attend la fenêtre suivante.
  if (info.retry > 0) await page.waitForTimeout(30_000 - (Date.now() % 30_000) + 500);
  const champ = page.getByLabel("Code à 6 chiffres de ton application d'authentification");
  await expect(champ).toBeVisible();
  await champ.pressSequentially(codeTotp(secret));
}

// Le lien de compte de l'en-tête : dans le menu sur un téléphone, dans la barre sur un ordinateur.
export async function lienDeCompte(page: Page, nom: "Se connecter" | "Mon espace") {
  const menu = page.getByRole("button", { name: "Ouvrir le menu" });
  const barre = page.getByRole("banner").getByRole("link", { name: nom, exact: true });
  // L'en-tête montre le lien une fois la session lue : on attend le lien ou le bouton du menu, pas un instant précis.
  await expect(barre.first().or(menu)).toBeVisible();
  if (await barre.first().isVisible()) return barre.first();
  await menu.click();
  return page.getByRole("dialog").getByRole("link", { name: nom, exact: true });
}
