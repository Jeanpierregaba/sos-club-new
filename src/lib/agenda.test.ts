import { describe, expect, it } from "vitest";

import { aCommence, momentEvenement } from "@/lib/agenda";

// Spec 075 : un événement modéré après son début s'approuve encore, sans invitation.
describe("aCommence", () => {
  const maintenant = new Date("2026-12-15T08:27:00Z");

  it("lit une heure de Lomé sans fuseau, comme un brouillon", () => {
    expect(aCommence("2026-12-15T06:50", maintenant)).toBe(true);
    expect(aCommence("2026-12-15T09:00", maintenant)).toBe(false);
  });

  it("lit une heure datée, comme un événement publié", () => {
    expect(aCommence("2026-12-15T06:50:00Z", maintenant)).toBe(true);
    expect(aCommence("2026-12-15T10:00:00+01:00", maintenant)).toBe(false);
  });

  it("compte l'heure exacte du début comme commencée", () => {
    expect(aCommence("2026-12-15T08:27", maintenant)).toBe(true);
  });

  it("ne dit rien d'une date absente ou illisible", () => {
    expect(aCommence(null, maintenant)).toBe(false);
    expect(aCommence(undefined, maintenant)).toBe(false);
    expect(aCommence("demain", maintenant)).toBe(false);
  });
});

describe("momentEvenement", () => {
  const maintenant = new Date("2026-12-15T08:27:00Z");

  it("écrit le jour et l'heure de Lomé, sans l'année en cours", () => {
    expect(momentEvenement("2026-12-15T06:50:00Z", maintenant)).toBe("15 décembre à 06 h 50");
  });

  it("ajoute l'année quand elle n'est pas celle d'aujourd'hui", () => {
    expect(momentEvenement("2025-12-15T06:50:00Z", maintenant)).toBe("15 décembre 2025 à 06 h 50");
  });
});
