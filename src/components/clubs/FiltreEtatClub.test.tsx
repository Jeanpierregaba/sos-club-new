import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { FiltreEtatClub } from "./FiltreEtatClub";

const compteurs = { tous: 42, actif: 7, en_constitution: 3 };

describe("FiltreEtatClub", () => {
  it("montre les trois choix en boutons, avec leurs compteurs, et marque le choix en cours", () => {
    render(<FiltreEtatClub etat="actif" compteurs={compteurs} onChange={() => {}} />);

    const groupe = screen.getByRole("group", { name: "État du club" });
    expect(groupe).toBeInTheDocument();
    const tous = screen.getByRole("button", { name: /Tous les établissements\s*42/ });
    const actif = screen.getByRole("button", { name: /Club actif\s*7/ });
    const constitution = screen.getByRole("button", { name: /Club en constitution\s*3/ });
    expect(actif).toHaveAttribute("aria-pressed", "true");
    expect(tous).toHaveAttribute("aria-pressed", "false");
    expect(constitution).toHaveAttribute("aria-pressed", "false");
    // Plus de liste déroulante discrète.
    expect(screen.queryByRole("combobox")).toBeNull();
  });

  it("transmet le choix cliqué", () => {
    const onChange = vi.fn();
    render(<FiltreEtatClub etat="tous" compteurs={compteurs} onChange={onChange} />);

    fireEvent.click(screen.getByRole("button", { name: /Club en constitution/ }));

    expect(onChange).toHaveBeenCalledWith("en_constitution");
  });
});
