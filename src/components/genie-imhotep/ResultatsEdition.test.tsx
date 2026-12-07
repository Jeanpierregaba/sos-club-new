import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ResultatsEdition } from "./ResultatsEdition";
import type { ClubGeniePublic, EditionGeniePublic } from "@/lib/api/client";

const club = (nom: string, dre = "Grand Lomé"): ClubGeniePublic => ({
  nom,
  etablissement: `Lycée ${nom}`,
  dre,
});
const [alpha, beta, gamma, delta] = [
  club("Alpha"),
  club("Beta", "Maritime"),
  club("Gamma", "Plateaux"),
  club("Delta", "Savanes"),
];

const edition = (changements: Partial<EditionGeniePublic> = {}): EditionGeniePublic => ({
  numero: 2,
  annee_scolaire: "2026-2027",
  coup_envoi: "2027-03-01T00:00:00Z",
  close: false,
  champion: null,
  inscriptions_du: null,
  inscriptions_au: null,
  clubs: [alpha, gamma, beta],
  rencontres: [],
  qualifications: [],
  primes: [],
  ...changements,
});

const rencontre = (
  etape: EditionGeniePublic["rencontres"][number]["etape"],
  a: ClubGeniePublic,
  b: ClubGeniePublic,
  points_a: number,
  points_b: number,
): EditionGeniePublic["rencontres"][number] => ({
  etape,
  groupe: null,
  joue_le: null,
  club_a: a,
  club_b: b,
  points_a,
  points_b,
  gagnant: points_a >= points_b ? "a" : "b",
});

const terminee = edition({
  close: true,
  champion: alpha,
  rencontres: [
    rencontre("demi", alpha, gamma, 120, 90),
    rencontre("demi", beta, delta, 80, 110),
    rencontre("finale", alpha, delta, 150, 140),
  ],
  qualifications: [{ etape: "demi", club: beta }],
  primes: [
    {
      joueur: "AfiQuiz",
      etablissement: "Lycée Alpha",
      club: "Alpha",
      distinction: "Meilleur joueur",
      rang: 1,
    },
    {
      joueur: null,
      etablissement: "Lycée Delta",
      club: null,
      distinction: "Révélation",
      rang: 2,
    },
  ],
});

describe("ResultatsEdition", () => {
  it("avant le coup d'envoi, ne montre que les clubs, région par région", () => {
    render(<ResultatsEdition edition={edition()} statut="a-venir" vue="hall-of-fame" />);
    expect(screen.queryByText("Les rencontres")).not.toBeInTheDocument();
    const maritime = screen.getByRole("region", { name: "DRE Maritime" });
    expect(within(maritime).getByText("Beta")).toBeInTheDocument();
    expect(screen.getAllByRole("region").map((r) => r.getAttribute("aria-label"))).toEqual([
      "DRE Grand Lomé",
      "DRE Plateaux",
      "DRE Maritime",
    ]);
  });

  it("sans club validé, le dit", () => {
    render(<ResultatsEdition edition={edition({ clubs: [] })} statut="a-venir" vue="palmares" />);
    expect(screen.getByText(/Aucun club validé/)).toBeInTheDocument();
  });

  it("le palmarès montre le podium et les primés par pseudonyme", () => {
    render(<ResultatsEdition edition={terminee} statut="terminee" vue="palmares" />);
    const podium = screen.getAllByRole("list")[0]!;
    expect(podium).toHaveTextContent(/^Champion nationalAlpha/);
    expect(podium).toHaveTextContent("FinalisteDelta");
    expect(podium).toHaveTextContent(/Demi-finalistes.*Gamma.*Beta/);
    expect(screen.getByText("AfiQuiz")).toBeInTheDocument();
    expect(screen.getByText("Lycée Alpha · Alpha")).toBeInTheDocument();
    // Un élève masqué : ni pseudonyme, ni club.
    expect(screen.getByText("Un élève de Lycée Delta")).toBeInTheDocument();
    expect(screen.getByText("Lycée Delta")).toBeInTheDocument();
  });

  it("le palmarès attend la finale pour son podium et la fin pour ses primés", () => {
    render(<ResultatsEdition edition={edition()} statut="en-cours" vue="palmares" />);
    expect(screen.getByText(/podium paraîtra/)).toBeInTheDocument();
    expect(screen.getByText(/seront dévoilés/)).toBeInTheDocument();
  });

  it("le Hall of Fame montre les phases jouées, la finale en tête, et les qualifiés", () => {
    render(<ResultatsEdition edition={terminee} statut="terminee" vue="hall-of-fame" />);
    const phases = screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
    expect(phases).toEqual(["Finale nationale", "Demi-finales"]);
    const finale = screen.getByRole("region", { name: "Finale nationale" });
    // Le score se lit aussi au lecteur d'écran.
    expect(within(finale).getByText("150 à 140")).toBeInTheDocument();
    expect(within(finale).getByLabelText("Vainqueur").closest("span")).toHaveTextContent("Alpha");
    const demies = screen.getByRole("region", { name: "Demi-finales" });
    expect(within(demies).getByText("Qualifiés sans rencontre")).toBeInTheDocument();
  });

  it("sans rencontre, le Hall of Fame l'annonce", () => {
    render(<ResultatsEdition edition={edition()} statut="en-cours" vue="hall-of-fame" />);
    expect(screen.getByText(/Aucune rencontre jouée/)).toBeInTheDocument();
  });
});
