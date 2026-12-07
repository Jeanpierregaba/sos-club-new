import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { RencontresEdition } from "./RencontresEdition";
import type { ClubResultatGenie, ResultatsGenieAdmin } from "@/lib/api/client";

const api = vi.hoisted(() => ({
  saisirRencontreGenie: vi.fn(),
  corrigerRencontreGenie: vi.fn(),
  supprimerRencontreGenie: vi.fn(),
  qualifierClubGenie: vi.fn(),
  retirerQualificationGenie: vi.fn(),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const club = (
  id: string,
  a_jouer: ClubResultatGenie["a_jouer"],
  dre = "Grand Lomé",
): ClubResultatGenie => ({
  id,
  nom: `Club ${id}`,
  etablissement: `Lycée ${id}`,
  dre,
  a_jouer,
});

const resultats = (changements: Partial<ResultatsGenieAdmin> = {}): ResultatsGenieAdmin => ({
  rencontres: [],
  qualifications: [],
  clubs: [club("a", "prefectorale"), club("b", "prefectorale"), club("c", "communale")],
  ...changements,
});

const finale = {
  id: "r1",
  etape: "finale" as const,
  groupe: null,
  dre_code: null,
  joue_le: "2027-05-20",
  club_a: { id: "a", nom: "Club a", etablissement: "Lycée a", dre: "Grand Lomé" },
  club_b: { id: "b", nom: "Club b", etablissement: "Lycée b", dre: "Maritime" },
  points_a: 150,
  points_b: 140,
  gagnant_id: "a",
  version: 3,
};

beforeEach(() => Object.values(api).forEach((f) => f.mockReset()));

const ouvrirSaisie = () =>
  fireEvent.click(screen.getByRole("button", { name: /Saisir une rencontre/ }));
const choisir = (libelle: string, valeur: string) =>
  fireEvent.change(screen.getByLabelText(libelle), { target: { value: valeur } });

describe("RencontresEdition", () => {
  it("ne propose que les clubs qui doivent jouer l'étape", () => {
    render(
      <RencontresEdition
        editionId="ed2"
        resultats={resultats()}
        saisisseur
        national
        close={false}
        onChange={vi.fn()}
      />,
    );
    ouvrirSaisie();
    const options = within(screen.getByLabelText("Club A")).getAllByRole("option");
    expect(options.map((o) => o.textContent)).toEqual([
      "Choisis un club",
      "Club a — Lycée a",
      "Club b — Lycée b",
    ]);
  });

  it("avant la nationale, le club B vient de la DRE du club A", () => {
    const clubs = [
      club("a", "prefectorale"),
      club("b", "prefectorale"),
      club("m", "prefectorale", "Maritime"),
    ];
    render(
      <RencontresEdition
        editionId="ed2"
        resultats={resultats({ clubs })}
        saisisseur
        national
        close={false}
        onChange={vi.fn()}
      />,
    );
    ouvrirSaisie();
    choisir("Club A", "a");
    const options = within(screen.getByLabelText("Club B")).getAllByRole("option");
    expect(options.map((o) => o.textContent)).toEqual(["Choisis un club", "Club b — Lycée b"]);
  });

  it("supprime une rencontre avec sa version", async () => {
    api.supprimerRencontreGenie.mockResolvedValue(undefined);
    render(
      <RencontresEdition
        editionId="ed2"
        resultats={resultats({ rencontres: [finale] })}
        saisisseur
        national
        close={false}
        onChange={vi.fn()}
      />,
    );
    // Une rencontre nationale n'affiche pas de DRE : seulement sa date.
    expect(screen.getByText(/^le /).textContent).not.toMatch(/DRE/);
    fireEvent.click(screen.getByRole("button", { name: /Supprimer/ }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: /Supprimer|Retirer/ }),
    );
    await waitFor(() => expect(api.supprimerRencontreGenie).toHaveBeenCalledWith("r1", 3));
  });

  it("à égalité, demande le gagnant puis envoie la saisie", async () => {
    api.saisirRencontreGenie.mockResolvedValue({});
    const onChange = vi.fn();
    render(
      <RencontresEdition
        editionId="ed2"
        resultats={resultats()}
        saisisseur
        national
        close={false}
        onChange={onChange}
      />,
    );
    ouvrirSaisie();
    choisir("Club A", "a");
    choisir("Club B", "b");
    choisir("Points de Club a", "100");
    choisir("Points de Club b", "100");
    fireEvent.click(screen.getByRole("radio", { name: "Club b" }));
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer la rencontre" }));

    await waitFor(() => expect(onChange).toHaveBeenCalled());
    expect(api.saisirRencontreGenie).toHaveBeenCalledWith("ed2", {
      etape: "prefectorale",
      groupe: null,
      joue_le: null,
      club_a_id: "a",
      club_b_id: "b",
      points_a: 100,
      points_b: 100,
      gagnant_id: "b",
    });
  });

  it("une DRE ne saisit pas la phase nationale", () => {
    render(
      <RencontresEdition
        editionId="ed2"
        resultats={resultats({ rencontres: [finale] })}
        saisisseur
        national={false}
        close={false}
        onChange={vi.fn()}
      />,
    );
    expect(screen.getByText("Finale")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Corriger/ })).not.toBeInTheDocument();
    ouvrirSaisie();
    const etapes = within(screen.getByLabelText("Étape")).getAllByRole("option");
    expect(etapes.map((o) => o.textContent)).not.toContain("Finale");
  });

  it("corrige les points avec la version de la rencontre", async () => {
    api.corrigerRencontreGenie.mockResolvedValue({});
    render(
      <RencontresEdition
        editionId="ed2"
        resultats={resultats({ rencontres: [finale] })}
        saisisseur
        national
        close={false}
        onChange={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Corriger/ }));
    choisir("Points de Club b", "160");
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer" }));

    await waitFor(() =>
      expect(api.corrigerRencontreGenie).toHaveBeenCalledWith("r1", {
        version: 3,
        points_a: 150,
        points_b: 160,
        gagnant_id: null,
        groupe: null,
        joue_le: "2027-05-20",
      }),
    );
  });

  it("édition close ou sans le droit : lecture seule", () => {
    const { rerender } = render(
      <RencontresEdition
        editionId="ed2"
        resultats={resultats({ rencontres: [finale] })}
        saisisseur
        national
        close
        onChange={vi.fn()}
      />,
    );
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    rerender(
      <RencontresEdition
        editionId="ed2"
        resultats={resultats({ rencontres: [finale] })}
        saisisseur={false}
        national
        close={false}
        onChange={vi.fn()}
      />,
    );
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
