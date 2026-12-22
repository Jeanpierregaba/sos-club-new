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
  garderMonCompte: vi.fn(),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const compte = (role: Moi["role"], demandee: string | null = null): Moi => ({
  id: "u-1",
  identifiant: "ama",
  prenom: "Ama",
  nom: "K",
  role,
  mot_de_passe_provisoire: false,
  suppression_demandee_le: demandee,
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

beforeEach(() => {
  vi.clearAllMocks();
});

describe("MesDonnees (specs 063 et 079)", () => {
  it("n'a plus de case d'opposition : un élève s'oppose par écrit", async () => {
    api.chargerMoi.mockResolvedValue(compte("eleve"));
    await afficher();

    expect(await screen.findByText(/Écris à l'équipe des Clubs Santé/)).toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  });

  it("ne parle pas des classements à un visiteur, mais propose la suppression", async () => {
    api.chargerMoi.mockResolvedValue(compte("visiteur"));
    await afficher();

    expect(await screen.findByRole("button", { name: /Supprimer mon compte/ })).toBeInTheDocument();
    expect(screen.queryByText(/classements publics/)).not.toBeInTheDocument();
  });

  it("montre la demande en cours et permet de la retirer", async () => {
    api.chargerMoi
      .mockResolvedValueOnce(compte("eleve", "2026-12-20T10:00:00Z"))
      .mockResolvedValue(compte("eleve"));
    api.garderMonCompte.mockResolvedValue(undefined);
    await afficher();

    expect(await screen.findByRole("status")).toHaveTextContent(/envoyée à l'équipe depuis le/);
    expect(screen.queryByRole("button", { name: /Supprimer mon compte/ })).not.toBeInTheDocument();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Retirer ma demande/ }));
    });

    expect(api.garderMonCompte).toHaveBeenCalled();
    expect(await screen.findByRole("button", { name: /Supprimer mon compte/ })).toBeInTheDocument();
  });

  it("n'affiche rien pour un collaborateur", async () => {
    api.chargerMoi.mockResolvedValue(compte("admin"));
    await afficher();

    await act(async () => {});
    expect(screen.queryByRole("button", { name: /Supprimer mon compte/ })).not.toBeInTheDocument();
  });

  it("demande le mot de passe, puis annonce que la demande attend l'équipe", async () => {
    api.chargerMoi.mockResolvedValue(compte("eleve"));
    api.demanderEffacement.mockResolvedValue({
      demandee_le: "2026-12-22T10:00:00Z",
      effacement_prevu_le: null,
    });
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
    expect(await screen.findByRole("status")).toHaveTextContent(
      /Ton compte reste ouvert en attendant/,
    );
  });

  it("annonce la date de l'effacement si le délai court déjà", async () => {
    api.chargerMoi.mockResolvedValue(compte("encadreur"));
    api.demanderEffacement.mockResolvedValue({
      demandee_le: null,
      effacement_prevu_le: "2027-01-01T10:00:00Z",
    });
    await afficher();

    fireEvent.click(await screen.findByRole("button", { name: /Supprimer mon compte/ }));
    fireEvent.change(screen.getByLabelText("Ton mot de passe"), {
      target: { value: "secret-de-test" },
    });
    await act(async () => {
      fireEvent.click(screen.getAllByRole("button", { name: /Supprimer mon compte/ }).at(-1)!);
    });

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
