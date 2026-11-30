import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { BandeauFiche } from "./BandeauFiche";

vi.mock("@tanstack/react-router", () => ({
  Link: ({ to, children }: { to: string; children: React.ReactNode }) => (
    <a href={to}>{children}</a>
  ),
}));

const maintenant = new Date("2026-12-01T10:00:00Z");
const espace = { fiche_complete: false, fiche_avant_le: "2026-12-06T09:00:00Z", restreint: false };

describe("BandeauFiche (spec 053)", () => {
  it("annonce les jours qui restent et mène à la fiche", () => {
    render(<BandeauFiche espace={espace} maintenant={maintenant} />);
    expect(screen.getByText("5 jours")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Compléter ma fiche" })).toHaveAttribute(
      "href",
      "/ma-fiche",
    );
  });

  it("explique la restriction une fois le délai passé", () => {
    render(<BandeauFiche espace={{ ...espace, restreint: true }} maintenant={maintenant} />);
    expect(screen.getByText(/compte est restreint/)).toBeInTheDocument();
    expect(screen.queryByText(/Il te reste/)).not.toBeInTheDocument();
  });

  it("disparaît quand la fiche est complète", () => {
    const { container } = render(<BandeauFiche espace={{ ...espace, fiche_complete: true }} />);
    expect(container).toBeEmptyDOMElement();
  });
});
