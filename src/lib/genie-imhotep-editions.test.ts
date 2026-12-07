import { describe, expect, it } from "vitest";

import {
  editionDepuisApi,
  editions,
  fusionnerEditions,
  libelleSaison,
  ordinal,
  trouverEdition,
} from "./genie-imhotep-editions";

const MAINTENANT = Date.parse("2027-01-15T12:00:00Z");
const api = (changements: Partial<Parameters<typeof editionDepuisApi>[0]> = {}) => ({
  numero: 2,
  annee_scolaire: "2026-2027",
  coup_envoi: "2027-03-01T00:00:00Z",
  close: false,
  champion: null,
  ...changements,
});

describe("éditions du Génie Imhotep", () => {
  it("ne garde en dur que la 1re édition, terminée, avec son champion", () => {
    expect(editions.map((e) => e.id)).toEqual(["2025-2026"]);
    expect(trouverEdition("2025-2026")?.champion).toBeTruthy();
    expect(trouverEdition("2026-2027")).toBeUndefined();
  });

  it("donne son statut à une édition de l'API", () => {
    expect(editionDepuisApi(api(), MAINTENANT)).toEqual({
      id: "2026-2027",
      numero: 2,
      statut: "a-venir",
      debut: "2027-03-01T00:00:00Z",
    });
    expect(editionDepuisApi(api({ coup_envoi: null }), MAINTENANT).statut).toBe("a-venir");
    expect(editionDepuisApi(api({ coup_envoi: "2027-01-10T08:00:00Z" }), MAINTENANT).statut).toBe(
      "en-cours",
    );
    const close = editionDepuisApi(
      api({
        close: true,
        champion: { nom: "Club Santé Tokoin", etablissement: "Lycée", dre: "Golfe" },
      }),
      MAINTENANT,
    );
    expect(close).toMatchObject({ statut: "terminee", champion: "Club Santé Tokoin" });
  });

  it("ajoute les éditions de l'API après les éditions figées, sans doublon", () => {
    const toutes = fusionnerEditions(
      [
        api({ numero: 3, annee_scolaire: "2027-2028" }),
        api(),
        api({ annee_scolaire: "2025-2026", numero: 1 }),
      ],
      MAINTENANT,
    );
    expect(toutes.map((e) => e.id)).toEqual(["2025-2026", "2026-2027", "2027-2028"]);
    expect(toutes[0]?.champion).toBe(editions[0]?.champion);
  });

  it("écrit les ordinaux et les saisons en français", () => {
    expect(ordinal(1)).toBe("1re");
    expect(ordinal(2)).toBe("2e");
    expect(libelleSaison("2025-2026")).toBe("2025 – 2026");
  });
});
