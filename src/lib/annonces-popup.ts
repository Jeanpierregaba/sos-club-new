// Annonces en popup (spec 069) : où le popup s'affiche, et une seule fois par visite.

// Le popup ne s'affiche ni dans l'admin, ni sur les pages où l'on se connecte ou qui remplacent le site.
const EXCLUES = [
  "/admin",
  "/connexion",
  "/inscription",
  "/activation",
  "/mot-de-passe-oublie",
  "/mot-de-passe",
  "/courriel",
  "/maintenance",
  "/site-officiel",
];
export const popupPermis = (cheminSansLangue: string) =>
  !EXCLUES.some((e) => cheminSansLangue === e || cheminSansLangue.startsWith(`${e}/`));

// Une fois par visite : la version fermée est notée dans le stockage de la session (l'onglet).
const CLE_VUE = "annonce-vue";
export const marqueVue = (a: { id: string; version: number }) => `${a.id}:${a.version}`;
export function dejaVue(a: { id: string; version: number }): boolean {
  try {
    return window.sessionStorage.getItem(CLE_VUE) === marqueVue(a);
  } catch {
    return false;
  }
}
export function noterVue(a: { id: string; version: number }): void {
  try {
    window.sessionStorage.setItem(CLE_VUE, marqueVue(a));
  } catch {
    // Stockage refusé (navigation privée stricte) : le popup reviendra au prochain chargement complet.
  }
}

// Un lien interne commence par « / », sans « // » ni « \\ » (qu'un navigateur lit comme « / ») : sinon il mènerait
// vers un autre site. L'API refuse déjà ces liens ; le site ne s'y fie pas.
export const lienInterne = (lien: string) =>
  lien.startsWith("/") && !lien.startsWith("//") && !lien.includes("\\");
