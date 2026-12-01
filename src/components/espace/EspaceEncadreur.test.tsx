import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { EspaceEncadreur } from "./EspaceEncadreur";
import type { EspaceEncadreur as Espace } from "@/lib/api/client";

const api = vi.hoisted(() => ({ chargerMesPartages: vi.fn() }));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const espace = (etat: Espace["etat"]): Espace => ({
  etat,
  demande_le: "2026-11-28T10:00:00Z",
  decide_le: null,
  motif_refus: etat === "refuse" ? "Le téléphone ne répond pas." : null,
  fonction: "enseignant",
  fonction_precision: null,
  discipline: null,
  commune: "Golfe 2",
  email: "afi@exemple.tg",
  telephone: "+22890000000",
  etablissement: {
    id: "etab-1",
    nom: "Lycée de Tokoin I",
    statut: "actif",
    iesg: "IESG Golfe",
    dre_code: "grand-lome",
    dre: "Grand Lomé",
    region: "Maritime",
  },
  version: 1,
  points: etat === "actif" ? { semestre: null, points_semestre: 0, total: 100, lignes: [] } : null,
});

async function afficher(etat: Espace["etat"]) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const route = createRootRoute({
    component: () => (
      <QueryClientProvider client={client}>
        <EspaceEncadreur espace={espace(etat)} prenom="Afi" />
      </QueryClientProvider>
    ),
  });
  const router = createRouter({
    routeTree: route,
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  render(<RouterProvider router={router} />);
  await act(() => router.load());
}

beforeEach(() => {
  vi.clearAllMocks();
  api.chargerMesPartages.mockResolvedValue({ partages: [] });
});

describe("EspaceEncadreur : Mes partages", () => {
  it.each(["en_attente", "refuse"] as const)(
    "reste caché, sans appel à l'API, pour un compte %s",
    async (etat) => {
      await afficher(etat);

      expect(screen.getByText("Mon")).toBeInTheDocument();
      expect(screen.queryByRole("heading", { name: "Mes partages" })).not.toBeInTheDocument();
      expect(api.chargerMesPartages).not.toHaveBeenCalled();
    },
  );

  it("s'affiche pour un compte vérifié", async () => {
    await afficher("actif");

    expect(await screen.findByRole("heading", { name: "Mes partages" })).toBeInTheDocument();
    expect(api.chargerMesPartages).toHaveBeenCalled();
  });
});
