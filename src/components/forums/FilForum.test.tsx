import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { FilForum } from "./FilForum";
import { ErreurApi, type ForumDetail, type MessageForum, type Moi } from "@/lib/api/client";

const api = vi.hoisted(() => ({
  chargerMoi: vi.fn(),
  chargerMessagesForum: vi.fn(),
  chargerMesMessagesForum: vi.fn(),
  ecrireDansForum: vi.fn(),
  signalerMessage: vi.fn(),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const eleve: Moi = {
  id: "u-1",
  identifiant: "ama",
  prenom: "Ama",
  nom: "K",
  role: "eleve",
  mot_de_passe_provisoire: false,
  masquer_des_classements: false,
};
const forum: ForumDetail = {
  id: "f-1",
  visibilite: "prive",
  etat: "ouvert",
  titre: "La cantine",
  axe_code: "a",
  club: "Club Santé",
  anime_par: null,
  messages: 1,
  participants: 1,
  cree_le: "2026-12-01T10:00:00Z",
  dernier_message_le: null,
  presentation: "Parlons-en.",
  droits: { ecrire: true, signaler: true, animer: false, raison: null },
};
const piege = '<img src=x onerror="alert(1)"> **gras** https://x.tg';
const message: MessageForum = {
  id: "m-1",
  texte: piege,
  etat: "visible",
  signature: { profil: "eleve", nom: "Kofi", club: null, fonction: null },
  animateur: false,
  mien: false,
  reponse_a: null,
  cree_le: "2026-12-01T10:00:00Z",
  signale: false,
  motif: null,
  retire_par_auteur: false,
};
const page = (...messages: MessageForum[]) => ({
  messages,
  total: messages.length,
  page: 1,
  pages: 1,
});

globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

async function afficher(autres: Partial<ForumDetail> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const route = createRootRoute({
    component: () => (
      <QueryClientProvider client={client}>
        <FilForum forum={{ ...forum, ...autres }} />
      </QueryClientProvider>
    ),
  });
  const router = createRouter({
    routeTree: route,
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  const rendu = render(<RouterProvider router={router} />);
  await act(() => router.load());
  return rendu;
}

beforeEach(() => {
  vi.clearAllMocks();
  api.chargerMoi.mockResolvedValue(eleve);
  api.chargerMessagesForum.mockResolvedValue(page(message));
  api.chargerMesMessagesForum.mockResolvedValue([]);
});

describe("FilForum", () => {
  it("affiche un message tel quel, sans l'interpréter", async () => {
    const { container } = await afficher();
    expect(await screen.findByText(piege)).toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("ol a")).toBeNull();
  });

  it("cache le texte et la signature d'un message signalé, et n'offre rien dessus", async () => {
    api.chargerMessagesForum.mockResolvedValue(
      page({ ...message, etat: "masque", texte: null, signature: null }),
    );
    await afficher();
    expect(await screen.findByText(/en cours d'examen/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Répondre|Signaler/ })).not.toBeInTheDocument();
  });

  it("garde le texte quand l'envoi échoue, et explique le refus", async () => {
    api.ecrireDansForum.mockRejectedValue(new ErreurApi(422, "N'écris pas de numéro."));
    await afficher();
    const champ = await screen.findByLabelText("Ton message");
    fireEvent.change(champ, { target: { value: "Appelle-moi" } });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Envoyer/ })));
    expect(await screen.findByText("N'écris pas de numéro.")).toBeInTheDocument();
    expect(champ).toHaveValue("Appelle-moi");
  });

  it("répond à un message", async () => {
    api.ecrireDansForum.mockResolvedValue({});
    await afficher();
    fireEvent.click(await screen.findByRole("button", { name: /Répondre/ }));
    fireEvent.change(screen.getByLabelText("Ton message"), { target: { value: "Oui" } });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Envoyer/ })));
    expect(api.ecrireDansForum).toHaveBeenCalledWith("prive", "f-1", {
      texte: "Oui",
      reponse_a: "m-1",
      afficher_club: true,
    });
  });

  it("signale avec un motif", async () => {
    api.signalerMessage.mockResolvedValue(undefined);
    await afficher();
    fireEvent.click(await screen.findByRole("button", { name: /Signaler/ }));
    const dialogue = await screen.findByRole("dialog");
    const bouton = within(dialogue).getByRole("button", { name: "Signaler" });
    expect(bouton).toBeDisabled();
    fireEvent.change(within(dialogue).getByRole("textbox"), { target: { value: "Moquerie" } });
    await act(async () => fireEvent.click(bouton));
    expect(api.signalerMessage).toHaveBeenCalledWith("prive", "m-1", "Moquerie");
  });

  it("donne la raison quand on ne peut pas écrire, sans champ", async () => {
    await afficher({
      droits: { ecrire: false, signaler: true, animer: false, raison: "Ce forum est clos." },
    });
    expect(await screen.findByText("Ce forum est clos.")).toBeInTheDocument();
    expect(screen.queryByLabelText("Ton message")).not.toBeInTheDocument();
    // Un forum clos se signale encore.
    expect(screen.getByRole("button", { name: /Signaler/ })).toBeInTheDocument();
  });

  it("réserve l'animation aux messages d'élèves, et le retrait au privé", async () => {
    api.chargerMoi.mockResolvedValue({ ...eleve, role: "encadreur" });
    api.chargerMessagesForum.mockResolvedValue(
      page(message, {
        ...message,
        id: "m-2",
        texte: "Bonjour",
        animateur: true,
        signature: { profil: "encadreur", nom: "Kossi A.", club: null, fonction: null },
      }),
    );
    const droits = { ecrire: true, signaler: true, animer: true, raison: null };
    const { unmount } = await afficher({ droits });
    expect(await screen.findAllByRole("button", { name: /Exclure du forum/ })).toHaveLength(1);
    expect(screen.getAllByRole("button", { name: /Retirer le message/ })).toHaveLength(1);
    unmount();
    await afficher({ droits, visibilite: "public" });
    expect(await screen.findAllByRole("button", { name: /Exclure du forum/ })).toHaveLength(1);
    expect(screen.queryByRole("button", { name: /Retirer le message/ })).not.toBeInTheDocument();
  });

  it("invite un visiteur à se connecter, sur un forum public", async () => {
    api.chargerMoi.mockResolvedValue(null);
    await afficher({
      visibilite: "public",
      droits: { ecrire: false, signaler: false, animer: false, raison: "Connecte-toi." },
    });
    expect(await screen.findByRole("link", { name: "Connecte-toi" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Signaler/ })).not.toBeInTheDocument();
  });

  it("montre à son auteur son message public en attente", async () => {
    api.chargerMesMessagesForum.mockResolvedValue([
      { id: "m-9", texte: "Le mien", etat: "en_attente", motif: null, cree_le: message.cree_le },
    ]);
    await afficher({ visibilite: "public" });
    expect(await screen.findByText(/en attente de validation/)).toBeInTheDocument();
    expect(screen.getByText("Le mien")).toBeInTheDocument();
  });
});
