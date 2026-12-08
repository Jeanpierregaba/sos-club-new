import { describe, expect, it } from "vitest";

import type { AnnonceAdmin } from "@/lib/api/client";

import { champsDe, saisieDe, saisieVide } from "./annonces-admin";

describe("saisie d'une annonce (spec 069)", () => {
  it("les heures saisies à Lomé partent en UTC, un lien vide devient nul", () => {
    expect(
      champsDe({
        titre: "Finale",
        texte_alternatif: "Finale nationale",
        lien: "  ",
        debut: "2026-12-08T09:15",
        fin: "2026-12-15T18:00",
      }),
    ).toEqual({
      titre: "Finale",
      texte_alternatif: "Finale nationale",
      lien: null,
      debut: "2026-12-08T09:15:00Z",
      fin: "2026-12-15T18:00:00Z",
    });
  });

  it("une nouvelle saisie dure une semaine ; une annonce existante se relit telle quelle", () => {
    const vide = saisieVide(new Date("2026-12-08T09:15:00Z"));
    expect(vide.debut).toBe("2026-12-08T09:15");
    expect(vide.fin).toBe("2026-12-15T09:15");
    const existante = {
      titre: "Finale",
      texte_alternatif: "Finale nationale",
      lien: null,
      debut: "2026-12-08T09:15:00Z",
      fin: "2026-12-15T18:00:00Z",
    } as AnnonceAdmin;
    expect(champsDe(saisieDe(existante))).toEqual({
      titre: "Finale",
      texte_alternatif: "Finale nationale",
      lien: null,
      debut: "2026-12-08T09:15:00Z",
      fin: "2026-12-15T18:00:00Z",
    });
  });

  it("une date non modifiée garde ses secondes : une annonce arrêtée reste modifiable", () => {
    // Arrêtée 20 secondes après son début : à la minute, début et fin seraient égaux.
    const arretee = {
      titre: "Finale",
      texte_alternatif: "Finale nationale",
      lien: "/agenda",
      debut: "2026-12-08T09:15:10.123456Z",
      fin: "2026-12-08T09:15:30.5Z",
    } as AnnonceAdmin;
    const saisie = { ...saisieDe(arretee), titre: "Finale nationale" };
    expect(champsDe(saisie, arretee)).toMatchObject({
      titre: "Finale nationale",
      debut: arretee.debut,
      fin: arretee.fin,
    });
    expect(champsDe({ ...saisie, fin: "2026-12-09T18:00" }, arretee).fin).toBe(
      "2026-12-09T18:00:00Z",
    );
  });
});
