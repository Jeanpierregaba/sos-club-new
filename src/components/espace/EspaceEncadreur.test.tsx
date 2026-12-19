import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { EspaceEncadreur } from "./EspaceEncadreur";
import type { EspaceEncadreur as Espace } from "@/lib/api/client";

const api = vi.hoisted(() => ({
  chargerMesPartages: vi.fn(),
  chercherEtablissements: vi.fn(),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const espace = (etat: Espace["etat"], champs: Partial<Espace> = {}): Espace => ({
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
  ...champs,
});

const kara: Espace["etablissement"] = {
  id: "etab-2",
  nom: "Lycée de Kara",
  statut: "actif",
  iesg: "IESG Kozah",
  dre_code: "kara",
  dre: "Kara",
};

async function afficher(etat: Espace["etat"], champs: Partial<Espace> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const route = createRootRoute({
    component: () => (
      <QueryClientProvider client={client}>
        <EspaceEncadreur espace={espace(etat, champs)} prenom="Afi" />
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
  api.chercherEtablissements.mockResolvedValue([kara]);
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

// Spec 077 : l'encadrant déjà validé repasse par l'équipe quand il change d'établissement.
describe("EspaceEncadreur : changement d'établissement", () => {
  const AVERTISSEMENT = /l'équipe doit de nouveau valider ton compte/;

  const choisirKara = async () => {
    fireEvent.click(await screen.findByRole("button", { name: /Modifier/ }));
    expect(screen.queryByText(AVERTISSEMENT)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Enregistrer" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Changer" }));
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "kara" } });
    fireEvent.click(await screen.findByText("Lycée de Kara"));
  };

  it("prévient un encadrant actif avant d'enregistrer", async () => {
    await afficher("actif");
    await choisirKara();

    expect(screen.getByText(AVERTISSEMENT)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Changer d'établissement" })).toBeInTheDocument();
  });

  it("ne prévient pas un encadrant encore en attente", async () => {
    await afficher("en_attente");
    await choisirKara();

    expect(screen.queryByText(AVERTISSEMENT)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Enregistrer" })).toBeInTheDocument();
  });

  it("explique l'attente d'un changement, sans promettre de points de bienvenue", async () => {
    await afficher("en_attente", {
      etablissement: kara,
      etablissement_precedent: espace("actif").etablissement,
    });

    expect(
      screen.getByText("Ton changement d'établissement est en cours de vérification."),
    ).toBeInTheDocument();
    expect(screen.getByText("De Lycée de Tokoin I à Lycée de Kara")).toBeInTheDocument();
    expect(screen.getByText("Ancien établissement")).toBeInTheDocument();
    expect(screen.queryByText(/points de bienvenue/)).not.toBeInTheDocument();
  });

  it("parle d'un retour quand il a remis l'établissement déjà validé", async () => {
    await afficher("en_attente", { etablissement_precedent: espace("actif").etablissement });

    expect(screen.getByText("Retour à Lycée de Tokoin I")).toBeInTheDocument();
  });

  it("distingue le refus d'un changement de celui d'une inscription", async () => {
    await afficher("refuse", {
      etablissement: kara,
      etablissement_precedent: espace("actif").etablissement,
    });

    expect(
      screen.getByText("L'équipe n'a pas validé ton changement d'établissement."),
    ).toBeInTheDocument();
    expect(screen.getByText(/tu peux remettre l'ancien/)).toBeInTheDocument();
  });

  it("garde les messages de l'inscription pour un encadrant jamais validé", async () => {
    await afficher("en_attente");

    expect(screen.getByText("Ton inscription est en cours de vérification.")).toBeInTheDocument();
    expect(screen.getByText(/points de bienvenue/)).toBeInTheDocument();
  });
});
