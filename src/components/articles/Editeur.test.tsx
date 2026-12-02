import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ArticleAuteur } from "@/lib/api/client";

const appels = vi.hoisted(() => ({
  publierArticleEquipe: vi.fn(),
  soumettreArticle: vi.fn(),
  modifierArticle: vi.fn(),
}));
vi.mock("@tanstack/react-router", () => ({
  useNavigate: () => vi.fn(),
  useRouter: () => ({ invalidate: vi.fn() }),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...appels,
}));

const { Editeur } = await import("./Editeur");

const article = (autres: Partial<ArticleAuteur> = {}) =>
  ({
    id: "a1",
    etat: "brouillon",
    version: 3,
    champs: {
      titre: "Titre",
      chapo: "Un chapô assez long",
      texte: "X",
      axe_code: "axe",
      afficher_club: true,
    },
    en_ligne: false,
    adresse: null,
    modifiable: true,
    soumettable: true,
    supprimable: true,
    derniere_decision: null,
    photos: [],
    soumis_le: null,
    publie_le: null,
    modifie_le: "2026-12-02T10:00:00Z",
    ...autres,
  }) as ArticleAuteur;

const axes = [{ code: "axe", libelle: "Un axe" }] as never;

describe("Éditeur d'un article de l'équipe (spec 061)", () => {
  beforeEach(() => vi.clearAllMocks());

  it("publie directement avec « Contenus : approuver »", async () => {
    appels.publierArticleEquipe.mockResolvedValue(article({ etat: "publie", en_ligne: true }));
    render(
      <Editeur
        article={article()}
        axes={axes}
        eleve={false}
        nature="equipe"
        droits={{ publier: true, soumettre: true }}
      />,
    );

    expect(screen.queryByRole("button", { name: /Envoyer en relecture/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Publier" }));

    await waitFor(() => expect(appels.publierArticleEquipe).toHaveBeenCalledWith("a1", 3));
    expect(await screen.findByText("L'article est publié.")).toBeInTheDocument();
  });

  it("envoie en relecture sans le droit de publier", () => {
    render(
      <Editeur
        article={article()}
        axes={axes}
        eleve={false}
        nature="equipe"
        droits={{ publier: false, soumettre: true }}
      />,
    );

    expect(screen.queryByRole("button", { name: "Publier" })).toBeNull();
    expect(screen.getByRole("button", { name: /Envoyer en relecture/ })).toBeEnabled();
  });

  it("ne propose ni publier ni envoyer sans aucun des deux droits", () => {
    render(
      <Editeur
        article={article()}
        axes={axes}
        eleve={false}
        nature="equipe"
        droits={{ publier: false, soumettre: false }}
      />,
    );

    expect(screen.queryByRole("button", { name: "Publier" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Envoyer en relecture/ })).toBeNull();
  });

  it("propose de republier un article retiré du site", () => {
    render(
      <Editeur
        article={article({ etat: "depublie", soumettable: false, supprimable: false })}
        axes={axes}
        eleve={false}
        nature="equipe"
        droits={{ publier: true, soumettre: true }}
      />,
    );

    expect(screen.getByRole("button", { name: "Republier" })).toBeEnabled();
  });

  it("publie une version en relecture sans la modifier", async () => {
    appels.publierArticleEquipe.mockResolvedValue(article({ etat: "publie", en_ligne: true }));
    render(
      <Editeur
        article={article({ etat: "en_attente", modifiable: false, soumettable: false })}
        axes={axes}
        eleve={false}
        nature="equipe"
        droits={{ publier: true, soumettre: true }}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Publier" }));

    await waitFor(() => expect(appels.publierArticleEquipe).toHaveBeenCalledWith("a1", 3));
    expect(appels.modifierArticle).not.toHaveBeenCalled();
  });

  it("garde « Soumettre à l'équipe » pour un élève", () => {
    render(<Editeur article={article()} axes={axes} eleve />);

    expect(screen.getByRole("button", { name: /Soumettre à l'équipe/ })).toBeInTheDocument();
  });
});
