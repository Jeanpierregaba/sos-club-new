import {
  chargerEditionGeniePublique,
  chargerEditionsGeniePubliques,
  ErreurApi,
  type EditionGeniePublic,
  type EditionGenieResumePublic,
} from "@/lib/api/client";
import { CHAMPION, type JoueurPrime } from "@/lib/genie-imhotep-resultats";
import { LANGUE_DE_BASE, langueCourante, ordinal as ordinalDeLaLangue } from "@/lib/langues";

// Éditions du Championnat national Génie Imhotep, de la plus ancienne à la plus récente.
// Chaque édition a sa page dans le Hall of Fame (/genie-imhotep/hall-of-fame/<id>) et dans le Palmarès
// (/genie-imhotep/palmares/<id>). La 1re édition reste en données figées (genie-imhotep-resultats.ts) ; les
// suivantes viennent de l'API, créées et tenues par l'équipe dans l'admin (spec 068).

export type Edition = {
  id: string;
  numero: number;
  // Une édition de l'API est « à venir » avant son coup d'envoi, « en cours » ensuite, « terminée » une fois close.
  statut: "terminee" | "en-cours" | "a-venir";
  // Coup d'envoi, en UTC (ISO 8601). Seulement pour une édition de l'API.
  debut?: string;
  // Le champion national, une fois désigné.
  champion?: string;
  // Les joueurs primés de la 1re édition (page Palmarès). Vide tant qu'AIMES-AFRIQUE n'a pas transmis la liste.
  joueursPrimes?: JoueurPrime[];
};

export const editions: Edition[] = [
  { id: "2025-2026", numero: 1, statut: "terminee", champion: CHAMPION, joueursPrimes: [] },
];

export const trouverEdition = (id: string) => editions.find((e) => e.id === id);

// Le statut se calcule dans le chargeur de la page : le serveur et le navigateur partagent ensuite le même.
export const editionDepuisApi = (
  e: Pick<
    EditionGenieResumePublic,
    "numero" | "annee_scolaire" | "coup_envoi" | "close" | "champion"
  >,
  maintenant = Date.now(),
): Edition => ({
  id: e.annee_scolaire,
  numero: e.numero,
  statut: e.close
    ? "terminee"
    : e.coup_envoi === null || Date.parse(e.coup_envoi) > maintenant
      ? "a-venir"
      : "en-cours",
  ...(e.coup_envoi ? { debut: e.coup_envoi } : {}),
  ...(e.champion ? { champion: e.champion.nom } : {}),
});

// Les éditions figées, puis celles de l'API qui ne sont pas figées, par numéro.
export const fusionnerEditions = (api: EditionGenieResumePublic[], maintenant = Date.now()) =>
  [
    ...editions,
    ...api
      .filter((e) => !trouverEdition(e.annee_scolaire))
      .map((e) => editionDepuisApi(e, maintenant)),
  ].sort((a, b) => a.numero - b.numero);

// Toutes les éditions ; si l'API ne répond pas, les éditions figées restent visibles.
export const chargerEditions = async (): Promise<Edition[]> => {
  try {
    return fusionnerEditions((await chargerEditionsGeniePubliques()).editions);
  } catch {
    return editions;
  }
};

export type EditionChargee =
  | { figee: Edition; api: null; edition: Edition }
  | { figee: null; api: EditionGeniePublic; edition: Edition };

// Une édition, figée ou de l'API. `null` : l'édition n'existe pas (page 404).
export const chargerEdition = async (id: string): Promise<EditionChargee | null> => {
  const figee = trouverEdition(id);
  if (figee) return { figee, api: null, edition: figee };
  try {
    const api = await chargerEditionGeniePublique(id);
    return { figee: null, api, edition: editionDepuisApi(api) };
  } catch (e) {
    if (e instanceof ErreurApi && (e.statut === 404 || e.statut === 422)) return null;
    throw e;
  }
};

// « 1re édition » en français (le mot est féminin) ; « 1st », « 1. » dans les autres langues (spec 052).
export const ordinal = (n: number) =>
  langueCourante() === LANGUE_DE_BASE ? (n === 1 ? "1re" : `${n}e`) : ordinalDeLaLangue(n);

export const libelleSaison = (id: string) => id.replace("-", " – ");
