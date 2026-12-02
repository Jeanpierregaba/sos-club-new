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

// Sous la une de l'accueil : rien, 1 ou 2 cartes fixes, puis un carrousel continu à partir de 3 (spec 062).
export const MIN_CARROUSEL = 3;
export type DispositionSuivants = "aucun" | "cartes" | "carrousel";
export const dispositionSuivants = (suivants: number): DispositionSuivants =>
  suivants <= 0 ? "aucun" : suivants < MIN_CARROUSEL ? "cartes" : "carrousel";
