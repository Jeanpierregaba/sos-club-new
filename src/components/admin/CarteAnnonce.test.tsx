import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { changerAnnonce, ErreurApi } from "@/lib/api/client";

import { BandeauAnnonce } from "./BandeauAnnonce";
import { CarteAnnonce } from "./CarteAnnonce";

vi.mock("@tanstack/react-router", async (original) => ({
  ...(await original<object>()),
  useRouter: () => ({ invalidate: vi.fn() }),
  Link: ({ children, to }: { children: React.ReactNode; to: string }) => (
    <a href={to}>{children}</a>
  ),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<object>()),
  changerAnnonce: vi.fn(),
}));

const appel = vi.mocked(changerAnnonce);
beforeEach(() => {
  appel.mockReset();
});

describe("CarteAnnonce", () => {
  it("active l'annonce après confirmation", async () => {
    appel.mockResolvedValue({ annonce_active: true, annonce_le: "2026-11-30T10:00:00Z" });
    render(<CarteAnnonce initial={{ annonce_active: false, annonce_le: null }} />);

    fireEvent.click(screen.getByRole("button", { name: "Activer l'annonce" }));
    expect(appel).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Confirmer" }));

    await waitFor(() =>
      expect(screen.getByText("Annonce du site officiel active")).toBeInTheDocument(),
    );
    expect(appel).toHaveBeenCalledWith(true);
  });

  it("garde l'état et montre l'erreur quand l'API refuse", async () => {
    appel.mockRejectedValue(new ErreurApi(403, "Accès refusé."));
    render(<CarteAnnonce initial={{ annonce_active: true, annonce_le: null }} />);

    fireEvent.click(screen.getByRole("button", { name: "Désactiver l'annonce" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirmer" }));

    expect(await screen.findByText("Accès refusé.")).toBeInTheDocument();
    expect(appel).toHaveBeenCalledWith(false);
  });
});

describe("BandeauAnnonce", () => {
  it("ne propose de gérer l'annonce qu'au super-administrateur", () => {
    const { rerender } = render(<BandeauAnnonce superAdmin={false} />);
    expect(screen.getByRole("status")).toHaveTextContent("L'annonce du site officiel est active");
    expect(screen.queryByRole("link")).toBeNull();
    rerender(<BandeauAnnonce superAdmin />);
    expect(screen.getByRole("link")).toHaveAttribute("href", "/admin/maintenance");
  });
});
