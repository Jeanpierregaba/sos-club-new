import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CarteRessource } from "./CarteRessource";
import type { RessourcePublique } from "@/lib/api/client";

const ressource: RessourcePublique = {
  id: "res-1",
  titre: "Se laver les mains",
  description: "Une fiche pour le club.",
  categorie: "fiche",
  axe_code: null,
  parution: null,
  fichier_octets: 512_000,
  pages: 2,
  telechargements: 3,
  publie_le: "2026-12-09T10:00:00Z",
  contenu_de_test: false,
  couverture: null,
};

describe("CarteRessource", () => {
  it("ne nomme pas la personne qui a validé le document (spec 073)", () => {
    render(<CarteRessource ressource={ressource} />);

    expect(screen.getByRole("heading", { name: "Se laver les mains" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Lire/ })).toBeInTheDocument();
    expect(screen.queryByText(/Validé par/)).toBeNull();
  });
});
