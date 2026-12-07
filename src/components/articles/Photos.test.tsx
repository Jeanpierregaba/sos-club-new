import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { ArticleAuteur } from "@/lib/api/client";

import { GaleriePhotos, Photos } from "./Photos";

const article = {
  id: "a1",
  etat: "brouillon",
  version: 1,
  champs: { titre: "T", chapo: "C", texte: "X", axe_code: "axe", afficher_club: true },
  en_ligne: false,
  adresse: null,
  modifiable: true,
  soumettable: true,
  supprimable: true,
  derniere_decision: null,
  photos: [],
  soumis_le: null,
  publie_le: null,
  modifie_le: "2026-11-07T10:00:00Z",
} as ArticleAuteur;

describe("Photos", () => {
  it("n'envoie pas de photo sans l'attestation", () => {
    render(<Photos article={article} modifiable onArticle={vi.fn()} />);
    const envoyer = screen.getByRole("button", { name: /Envoyer la photo/ });
    const champ = screen.getByLabelText(/Ajouter une photo/);

    fireEvent.change(champ, {
      target: { files: [new File(["x"], "p.jpg", { type: "image/jpeg" })] },
    });
    expect(envoyer).toBeDisabled();

    fireEvent.click(screen.getByRole("checkbox", { name: /accord des personnes reconnaissables/ }));
    expect(envoyer).toBeEnabled();
  });

  it("demande d'enregistrer le brouillon avant la première photo", () => {
    render(<Photos article={null} modifiable onArticle={vi.fn()} />);
    expect(screen.getByText(/Enregistre d'abord ton brouillon/)).toBeInTheDocument();
  });

  it("n'accepte que JPEG, PNG et WebP", () => {
    render(<Photos article={article} modifiable onArticle={vi.fn()} />);
    expect(screen.getByLabelText(/Ajouter une photo/)).toHaveAttribute(
      "accept",
      "image/jpeg,image/png,image/webp",
    );
  });
});

// La galerie de l'équipe (spec 067) : les mêmes gestes que l'auteur, plus « Remplacer ».
describe("GaleriePhotos en mode équipe", () => {
  const photo = (i: number) => ({
    id: `p${i}`,
    legende: i === 1 ? "Ancienne légende" : null,
    couverture: i === 1,
    ordre: i,
    largeur: 800,
    hauteur: 600,
    effacee: false,
  });
  const sujet = { id: "c1", version: 3, photos: [1, 2, 3, 4, 5].map(photo) };
  const operations = () => ({
    envoyer: vi.fn(),
    remplacer: vi.fn().mockResolvedValue(sujet),
    modifier: vi.fn(),
    retirer: vi.fn(),
    url: (id: string, photoId: string) => `/photos/${id}/${photoId}`,
  });

  it("remplace une photo même à 5 photos, avec l'attestation", async () => {
    const ops = operations();
    render(
      <GaleriePhotos sujet={sujet} vue={(s) => s} modifiable onSujet={vi.fn()} operations={ops} />,
    );
    // À 5 photos, plus d'ajout possible.
    expect(screen.queryByLabelText(/Ajouter une photo/)).not.toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: /^Remplacer$/ })[0]!);
    const champ = screen.getByLabelText(/Remplacer la photo « Ancienne légende »/);
    fireEvent.change(champ, {
      target: { files: [new File(["x"], "p.jpg", { type: "image/jpeg" })] },
    });
    // Pas de case « couverture » : la nouvelle photo garde le rôle de l'ancienne.
    expect(screen.queryByText(/En faire la photo de couverture/)).not.toBeInTheDocument();
    const valider = screen.getByRole("button", { name: /Remplacer la photo/ });
    expect(valider).toBeDisabled();

    fireEvent.click(screen.getByRole("checkbox", { name: /accord des personnes reconnaissables/ }));
    fireEvent.click(valider);
    await waitFor(() => expect(ops.remplacer).toHaveBeenCalledTimes(1));
    expect(ops.remplacer.mock.calls[0]!.slice(0, 2)).toEqual(["c1", "p1"]);
    expect(ops.remplacer.mock.calls[0]![2]).toMatchObject({ version: 3, legende: "" });
    expect(ops.envoyer).not.toHaveBeenCalled();
  });

  it("ajoute au lieu de remplacer si la photo visée a disparu entre-temps", async () => {
    const ops = operations();
    const { rerender } = render(
      <GaleriePhotos sujet={sujet} vue={(s) => s} modifiable onSujet={vi.fn()} operations={ops} />,
    );
    fireEvent.click(screen.getAllByRole("button", { name: /^Remplacer$/ })[0]!);
    // Un autre modérateur retire la photo visée : l'aperçu rechargé ne l'a plus.
    const sansP1 = { ...sujet, version: 4, photos: [2, 3, 4, 5].map(photo) };
    rerender(
      <GaleriePhotos sujet={sansP1} vue={(s) => s} modifiable onSujet={vi.fn()} operations={ops} />,
    );
    fireEvent.change(screen.getByLabelText(/Ajouter une photo/), {
      target: { files: [new File(["x"], "p.jpg", { type: "image/jpeg" })] },
    });
    fireEvent.click(screen.getByRole("checkbox", { name: /accord des personnes reconnaissables/ }));
    fireEvent.click(screen.getByRole("button", { name: /Envoyer la photo/ }));
    await waitFor(() => expect(ops.envoyer).toHaveBeenCalledTimes(1));
    expect(ops.remplacer).not.toHaveBeenCalled();
  });

  it("n'offre pas « Remplacer » sans l'opération (éditeur de l'auteur)", () => {
    const { remplacer: _, ...ops } = operations();
    render(
      <GaleriePhotos sujet={sujet} vue={(s) => s} modifiable onSujet={vi.fn()} operations={ops} />,
    );
    expect(screen.queryByRole("button", { name: /^Remplacer$/ })).not.toBeInTheDocument();
  });
});
