import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { deconnecter } from "@/lib/api/client";

import { PageSiteOfficiel } from "./PageSiteOfficiel";

vi.mock("@/lib/api/client", () => ({ deconnecter: vi.fn(() => Promise.reject(new Error())) }));

describe("PageSiteOfficiel", () => {
  it("annonce le site officiel, y mène, et garde la connexion de l'équipe", () => {
    render(<PageSiteOfficiel adresse="https://clubsante.org" />);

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

  it("ferme la session d'un compte ordinaire avant d'aller à la connexion, même si l'API échoue", async () => {
    const aller = vi.fn();
    vi.stubGlobal("location", { ...window.location, assign: aller });
    render(<PageSiteOfficiel adresse="https://clubsante.org" />);

    fireEvent.click(screen.getByRole("link", { name: "Connexion de l'équipe" }));

    await waitFor(() => expect(aller).toHaveBeenCalledWith(expect.stringMatching(/\/connexion$/)));
    expect(deconnecter).toHaveBeenCalledOnce();
    vi.unstubAllGlobals();
  });
});
