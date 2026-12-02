import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { MesDonnees } from "./MesDonnees";
import { ErreurApi, type Moi } from "@/lib/api/client";

const api = vi.hoisted(() => ({
  chargerMoi: vi.fn(),
  demanderEffacement: vi.fn(),
  masquerDesClassements: vi.fn(),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const compte = (role: Moi["role"], masquer = false): Moi => ({
  id: "u-1",
  identifiant: "ama",
  prenom: "Ama",
  nom: "K",
  role,
  mot_de_passe_provisoire: false,
  masquer_des_classements: masquer,
});

async function afficher() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const route = createRootRoute({
    component: () => (
      <QueryClientProvider client={client}>
        <MesDonnees />
      </QueryClientProvider>
    ),
  });
  const router = createRouter({
    routeTree: route,
    history: createMemoryHistory({ initialEntries: ["/mon-espace"] }),
  });
  render(<RouterProvider router={router} />);
  await act(() => router.load());
  return router;
}

// La case de Radix mesure sa taille ; jsdom n'a pas ResizeObserver.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

beforeEach(() => {
  vi.clearAllMocks();
});

describe("MesDonnees (spec 063)", () => {
  it("propose à un élève de sortir des classements publics", async () => {
    api.chargerMoi.mockResolvedValue(compte("eleve"));
    api.masquerDesClassements.mockResolvedValue({ masquer: true });
    await afficher();

    const caseOpposition = await screen.findByRole("checkbox", {
      name: /Ne pas apparaître dans les classements publics/,
    });
    expect(caseOpposition).not.toBeChecked();
    await act(async () => {
      fireEvent.click(caseOpposition);
    });

    expect(api.masquerDesClassements).toHaveBeenCalledWith(true);
    expect(caseOpposition).toBeChecked();
  });

  it("ne propose pas les classements à un visiteur, mais la suppression oui", async () => {
    api.chargerMoi.mockResolvedValue(compte("visiteur"));
    await afficher();

    expect(await screen.findByRole("button", { name: /Supprimer mon compte/ })).toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  });

  it("n'affiche rien pour un collaborateur", async () => {
    api.chargerMoi.mockResolvedValue(compte("admin"));
    await afficher();

    await act(async () => {});
    expect(screen.queryByRole("button", { name: /Supprimer mon compte/ })).not.toBeInTheDocument();
  });

  it("demande le mot de passe, puis annonce la date de l'effacement", async () => {
    api.chargerMoi.mockResolvedValue(compte("eleve"));
    api.demanderEffacement.mockResolvedValue({ effacement_prevu_le: "2027-01-01T10:00:00Z" });
    await afficher();

    fireEvent.click(await screen.findByRole("button", { name: /Supprimer mon compte/ }));
    const confirmer = screen.getAllByRole("button", { name: /Supprimer mon compte/ }).at(-1)!;
    expect(confirmer).toBeDisabled();
    expect(screen.getByText(/signés « Ancien membre »/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Ton mot de passe"), {
      target: { value: "secret-de-test" },
    });
    await act(async () => {
      fireEvent.click(confirmer);
    });

    expect(api.demanderEffacement).toHaveBeenCalledWith("secret-de-test");
    expect(await screen.findByRole("status")).toHaveTextContent(/ton compte sera effacé le/);
  });

  it("montre le refus de l'API sans fermer le dialogue", async () => {
    api.chargerMoi.mockResolvedValue(compte("eleve"));
    api.demanderEffacement.mockRejectedValue(new ErreurApi(403, "Ton mot de passe est incorrect."));
    await afficher();

    fireEvent.click(await screen.findByRole("button", { name: /Supprimer mon compte/ }));
    fireEvent.change(screen.getByLabelText("Ton mot de passe"), { target: { value: "faux" } });
    await act(async () => {
      fireEvent.click(screen.getAllByRole("button", { name: /Supprimer mon compte/ }).at(-1)!);
    });

    expect(await screen.findByText("Ton mot de passe est incorrect.")).toBeInTheDocument();
    expect(screen.getByLabelText("Ton mot de passe")).toBeInTheDocument();
  });
});
