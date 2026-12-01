// Annonce du site officiel (spec 054, preprod) : quelles pages elle remplace. L'API bloque de toute façon.

/** Ces pages restent ouvertes, pour que l'équipe se connecte. */
const PAGES_OUVERTES = [
  "/connexion",
  "/activation",
  "/mot-de-passe-oublie",
  "/mot-de-passe/nouveau",
  "/courriel/confirmer",
];

const sansBarre = (page: string) => page.replace(/(.)\/+$/, "$1");

/** La page (sans préfixe de langue) est-elle remplacée par l'annonce ? */
export const remplaceeParAnnonce = (page: string): boolean =>
  ![...PAGES_OUVERTES, "/site-officiel"].includes(sansBarre(page));

/** Où envoyer selon l'annonce, ou `null` pour rester sur la page. La maintenance, prioritaire, est traitée avant. */
export function redirectionAnnonce(
  page: string,
  siteOfficiel: string | null | undefined,
): "/" | "/site-officiel" | null {
  if (siteOfficiel) return remplaceeParAnnonce(page) ? "/site-officiel" : null;
  return sansBarre(page) === "/site-officiel" ? "/" : null;
}
