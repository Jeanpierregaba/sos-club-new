import { describe, expect, it } from "vitest";
import { z } from "zod";

import { memesMotsDePasse, MOTS_DE_PASSE_DIFFERENTS } from "./mot-de-passe";

const schema = z
  .object({ motDePasse: z.string(), confirmation: z.string() })
  .superRefine(memesMotsDePasse);

describe("memesMotsDePasse", () => {
  it("accepte deux mots de passe identiques", () => {
    expect(schema.safeParse({ motDePasse: "Soleil 42", confirmation: "Soleil 42" }).success).toBe(
      true,
    );
  });

  it("refuse une majuscule ou une espace de différence, sous la confirmation", () => {
    for (const confirmation of ["soleil 42", "Soleil 42 ", "Soleil42"]) {
      const resultat = schema.safeParse({ motDePasse: "Soleil 42", confirmation });
      expect(resultat.success).toBe(false);
      expect(resultat.error?.issues).toEqual([
        expect.objectContaining({ path: ["confirmation"], message: MOTS_DE_PASSE_DIFFERENTS }),
      ]);
    }
  });
});
