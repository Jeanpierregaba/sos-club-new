import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { Commentaires } from "./Commentaires";
import {
  ErreurApi,
  type AdminMoi,
  type CommentaireAuteur,
  type CommentairesPublics,
  type Moi,
} from "@/lib/api/client";

const api = vi.hoisted(() => ({
  chargerMoi: vi.fn(),
  chargerCommentaires: vi.fn(),
  chargerMesCommentaires: vi.fn(),
  commenterArticle: vi.fn(),
  chargerAdminMoi: vi.fn(),
  retirerCommentaireEquipe: vi.fn(),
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
const aucun: CommentairesPublics = { commentaires: [], page: 1, pages: 1, total: 0 };
const piege = '<img src=x onerror="alert(1)"> **gras**';
const un: CommentairesPublics = {
  commentaires: [
    {
      id: "c1",
      texte: piege,
      signature: { profil: "eleve", nom: "Kofi des Plateaux", club: "Club Santé", fonction: null },
      publie_le: "2026-11-08T10:00:00Z",
    },
  ],
  page: 1,
  pages: 1,
  total: 1,
};
const envoye: CommentaireAuteur = {
  id: "c2",
  texte: "Bravo !",
  etat: "publie",
  cree_le: "2026-11-08T10:00:00Z",
  publie_le: "2026-11-08T10:00:00Z",
  article: { adresse: "lavage", titre: "Le lavage des mains" },
  motif: null,
};

const moderateur = (droits: AdminMoi["droits"]): AdminMoi => ({
  id: "a-1",
  identifiant: "moderateur",
  prenom: "Afi",
  nom: "M",
  email: null,
  super_admin: false,
  perimetre_dre: null,
  droits,
  double_auth_active: true,
  double_auth_requise: false,
  annonce_active: false,
  passe_maintenance: false,
});

async function afficher() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const route = createRootRoute({
    component: () => (
      <QueryClientProvider client={client}>
        <Commentaires adresse="lavage" />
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

// La case de Radix mesure sa taille dans un formulaire ; jsdom n'a pas ResizeObserver.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

beforeEach(() => {
  vi.clearAllMocks();
  api.chargerMesCommentaires.mockResolvedValue({ commentaires: [] });
});

describe("Commentaires", () => {
  it("invite une personne non connectée à se connecter, sans champ", async () => {
    api.chargerMoi.mockResolvedValue(null);
    api.chargerCommentaires.mockResolvedValue(aucun);
    await afficher();

    expect(await screen.findByRole("link", { name: "Connecte-toi" })).toHaveAttribute(
      "href",
      "/connexion",
    );
    expect(screen.queryByLabelText("Ton commentaire")).not.toBeInTheDocument();
    expect(screen.getByText(/Personne n'a encore commenté/)).toBeInTheDocument();
  });

  it("affiche le texte tel quel, sans l'interpréter", async () => {
    api.chargerMoi.mockResolvedValue(null);
    api.chargerCommentaires.mockResolvedValue(un);
    const { container } = await afficher();

    expect(await screen.findByText(piege)).toBeInTheDocument();
    expect(screen.getByText("Kofi des Plateaux · Club Santé")).toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("strong")?.textContent).toBe("Kofi des Plateaux · Club Santé");
  });

  it("confirme la publication d'un élève et recharge la liste publique", async () => {
    api.chargerMoi.mockResolvedValue(eleve);
    api.chargerCommentaires.mockResolvedValue(aucun);
    api.commenterArticle.mockResolvedValue(envoye);
    await afficher();

    const champ = await screen.findByLabelText("Ton commentaire");
    const bouton = screen.getByRole("button", { name: /Envoyer/ });
    expect(bouton).toBeDisabled();
    fireEvent.change(champ, { target: { value: "Bravo !" } });
    api.chargerMesCommentaires.mockResolvedValue({ commentaires: [envoye] });
    api.chargerCommentaires.mockResolvedValue({
      ...un,
      commentaires: [{ ...un.commentaires[0], id: "c2", texte: "Bravo !" }],
    });
    await act(async () => fireEvent.click(bouton));

    expect(api.commenterArticle).toHaveBeenCalledWith("lavage", "Bravo !", true);
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Merci ! Ton commentaire est publié.",
    );
    expect(await screen.findByText("Bravo !")).toBeInTheDocument();
    expect(screen.queryByText(/en attente de validation/)).not.toBeInTheDocument();
    expect(champ).toHaveValue("");
  });

  it("montre encore un ancien commentaire en attente de validation", async () => {
    api.chargerMoi.mockResolvedValue(eleve);
    api.chargerCommentaires.mockResolvedValue(aucun);
    api.chargerMesCommentaires.mockResolvedValue({
      commentaires: [{ ...envoye, etat: "en_attente", publie_le: null }],
    });
    await afficher();

    expect(await screen.findByText(/en attente de validation/)).toBeInTheDocument();
  });

  it("laisse un collaborateur qui a le droit retirer un commentaire avec un motif", async () => {
    api.chargerMoi.mockResolvedValue({ ...eleve, role: "admin" });
    api.chargerAdminMoi.mockResolvedValue(
      moderateur([{ module: "moderation", action: "depublier" }]),
    );
    api.chargerCommentaires.mockResolvedValue(un);
    api.retirerCommentaireEquipe.mockResolvedValue(undefined);
    await afficher();

    await act(async () =>
      fireEvent.click(
        await screen.findByRole("button", {
          name: "Retirer le commentaire de Kofi des Plateaux · Club Santé",
        }),
      ),
    );
    const confirmer = await screen.findByRole("button", { name: /Retirer du site/ });
    fireEvent.change(screen.getByLabelText("Motif"), { target: { value: "Court" } });
    expect(confirmer).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Motif"), {
      target: { value: "  Propos blessant envers un élève.  " },
    });
    api.chargerCommentaires.mockResolvedValue(aucun);
    await act(async () => fireEvent.click(confirmer));

    expect(api.retirerCommentaireEquipe).toHaveBeenCalledWith(
      "c1",
      "Propos blessant envers un élève.",
    );
    expect(await screen.findByText(/Personne n'a encore commenté/)).toBeInTheDocument();
  });

  it("repart d'un motif vide après une annulation", async () => {
    api.chargerMoi.mockResolvedValue({ ...eleve, role: "admin" });
    api.chargerAdminMoi.mockResolvedValue(
      moderateur([{ module: "moderation", action: "depublier" }]),
    );
    api.chargerCommentaires.mockResolvedValue(un);
    await afficher();

    const retirer = await screen.findByRole("button", { name: /Retirer le commentaire/ });
    await act(async () => fireEvent.click(retirer));
    fireEvent.change(screen.getByLabelText("Motif"), { target: { value: "Motif du premier" } });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Annuler" })));
    await act(async () => fireEvent.click(retirer));

    expect(screen.getByLabelText("Motif")).toHaveValue("");
  });

  it("recharge la liste et explique quand le commentaire n'est plus là", async () => {
    api.chargerMoi.mockResolvedValue({ ...eleve, role: "admin" });
    api.chargerAdminMoi.mockResolvedValue(
      moderateur([{ module: "moderation", action: "depublier" }]),
    );
    api.chargerCommentaires.mockResolvedValue(un);
    api.retirerCommentaireEquipe.mockRejectedValue(
      new ErreurApi(404, "Ce commentaire est introuvable."),
    );
    await afficher();

    await act(async () =>
      fireEvent.click(await screen.findByRole("button", { name: /Retirer le commentaire/ })),
    );
    fireEvent.change(screen.getByLabelText("Motif"), {
      target: { value: "Propos blessant envers un élève." },
    });
    const appels = api.chargerCommentaires.mock.calls.length;
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Retirer du site/ })));

    expect(await screen.findByText(/pas dans ton périmètre/)).toBeInTheDocument();
    expect(api.chargerCommentaires.mock.calls.length).toBeGreaterThan(appels);
  });

  it("ne montre pas « Retirer » à un collaborateur sans le droit", async () => {
    api.chargerMoi.mockResolvedValue({ ...eleve, role: "admin" });
    api.chargerAdminMoi.mockResolvedValue(
      moderateur([{ module: "moderation", action: "approuver" }]),
    );
    api.chargerCommentaires.mockResolvedValue(un);
    await afficher();

    await screen.findByText(piege);
    await act(async () => {});
    expect(api.chargerAdminMoi).toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /Retirer/ })).not.toBeInTheDocument();
  });

  it("ne montre pas « Retirer » à un élève et ne demande pas ses droits d'équipe", async () => {
    api.chargerMoi.mockResolvedValue(eleve);
    api.chargerCommentaires.mockResolvedValue(un);
    await afficher();

    await screen.findByText(piege);
    expect(screen.queryByRole("button", { name: /Retirer/ })).not.toBeInTheDocument();
    expect(api.chargerAdminMoi).not.toHaveBeenCalled();
  });

  it("explique le plafond du jour", async () => {
    api.chargerMoi.mockResolvedValue(eleve);
    api.chargerCommentaires.mockResolvedValue(aucun);
    api.commenterArticle.mockRejectedValue(
      new ErreurApi(429, "Tu as déjà envoyé 20 commentaires aujourd'hui : réessaie demain."),
    );
    await afficher();

    fireEvent.change(await screen.findByLabelText("Ton commentaire"), {
      target: { value: "Encore un" },
    });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Envoyer/ })));

    expect(await screen.findByText(/20 commentaires aujourd'hui/)).toBeInTheDocument();
  });

  it("n'offre pas de champ à un collaborateur de l'équipe", async () => {
    api.chargerMoi.mockResolvedValue({ ...eleve, role: "admin" });
    api.chargerCommentaires.mockResolvedValue(aucun);
    await afficher();

    await screen.findByText(/Personne n'a encore commenté/);
    expect(screen.queryByLabelText("Ton commentaire")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Connecte-toi" })).not.toBeInTheDocument();
  });

  it("laisse un élève masquer son club", async () => {
    api.chargerMoi.mockResolvedValue(eleve);
    api.chargerCommentaires.mockResolvedValue(aucun);
    api.commenterArticle.mockResolvedValue(envoye);
    await afficher();

    fireEvent.change(await screen.findByLabelText("Ton commentaire"), {
      target: { value: "Bravo !" },
    });
    fireEvent.click(screen.getByRole("checkbox", { name: /Afficher mon club/ }));
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Envoyer/ })));

    expect(api.commenterArticle).toHaveBeenCalledWith("lavage", "Bravo !", false);
  });

  it("explique à un encadrant non vérifié qu'il ne peut pas encore commenter", async () => {
    api.chargerMoi.mockResolvedValue({ ...eleve, role: "encadreur" });
    api.chargerCommentaires.mockResolvedValue(aucun);
    api.chargerMesCommentaires.mockRejectedValue(
      new ErreurApi(
        403,
        "Ton compte encadrant doit d'abord être vérifié par l'équipe des Clubs Santé.",
      ),
    );
    await afficher();

    expect(await screen.findByText(/doit d'abord être vérifié/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Ton commentaire")).not.toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  });

  it("laisse un visiteur commenter, sans la case du club (spec 065)", async () => {
    api.chargerMoi.mockResolvedValue({ ...eleve, role: "visiteur" });
    api.chargerCommentaires.mockResolvedValue({
      ...un,
      commentaires: [
        {
          ...un.commentaires[0],
          texte: "Merci !",
          signature: { profil: "visiteur", nom: "Awa K.", club: null, fonction: null },
        },
      ],
    });
    api.commenterArticle.mockResolvedValue(envoye);
    await afficher();

    expect(await screen.findByText("Awa K. · Visiteur")).toBeInTheDocument();
    fireEvent.change(await screen.findByLabelText("Ton commentaire"), {
      target: { value: "Bravo !" },
    });
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: /Envoyer/ })));

    expect(api.commenterArticle).toHaveBeenCalledWith("lavage", "Bravo !", false);
  });
});
