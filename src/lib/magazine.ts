// Magazine (spec 061) : 12 articles à la fois, la une à part.
export const PAR_PAGE = 12;

// Les filtres d'une page du magazine. `une` vaut pour toutes les pages : l'API retire alors la une de chacune et
// compte les pages sans elle ; sans lui, la page 2 recommencerait un article trop tôt.
export const filtresPage = (axe: string | undefined, page: number) => ({
  axe,
  page,
  taille: PAR_PAGE,
  une: true,
});

// L'accueil ne fait défiler les articles qu'à partir de 3, après la une.
export const MIN_CARROUSEL = 3;
export const afficherCarrousel = (suivants: number) => suivants >= MIN_CARROUSEL;
