import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PageSiteOfficiel } from "./PageSiteOfficiel";

describe("PageSiteOfficiel", () => {
  it("annonce le site officiel, y mène, et garde la connexion de l'équipe", () => {
    render(<PageSiteOfficiel />);

    expect(
      screen.getByText(/Le site officiel des Clubs Santé est en ligne sur clubsante\.org/),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /clubsante\.org/ })).toHaveAttribute(
      "href",
      "https://clubsante.org",
    );
    expect(screen.getByRole("link", { name: "Connexion de l'équipe" })).toHaveAttribute(
      "href",
      "/connexion",
    );
  });
});
