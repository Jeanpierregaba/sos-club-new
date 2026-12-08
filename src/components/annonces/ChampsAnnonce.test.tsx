import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { saisieVide } from "@/lib/annonces-admin";

import { ChampsAnnonce } from "./ChampsAnnonce";

const saisie = saisieVide(new Date("2026-12-08T09:15:00Z"));

describe("champs d'une annonce (spec 069)", () => {
  it("l'image est obligatoire à la création et facultative en modification", () => {
    const { container, rerender } = render(
      <ChampsAnnonce
        saisie={saisie}
        onChange={vi.fn()}
        onFichier={vi.fn()}
        imageObligatoire
        progression={null}
      />,
    );
    const fichier = () => container.querySelector<HTMLInputElement>("input[type=file]")!;
    expect(fichier()).toBeRequired();
    expect(fichier()).toHaveAttribute("accept", "image/jpeg,image/png,image/webp");
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();

    rerender(
      <ChampsAnnonce
        saisie={saisie}
        onChange={vi.fn()}
        onFichier={vi.fn()}
        imageObligatoire={false}
        progression={0.4}
      />,
    );
    expect(fichier()).not.toBeRequired();
    expect(screen.getByText("Remplacer l'image (facultatif)")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Envoi de l'image" })).toBeInTheDocument();
  });

  it("transmet la saisie et le fichier choisi", () => {
    const onChange = vi.fn();
    const onFichier = vi.fn();
    const { container } = render(
      <ChampsAnnonce
        saisie={saisie}
        onChange={onChange}
        onFichier={onFichier}
        imageObligatoire
        progression={null}
      />,
    );
    fireEvent.change(screen.getByPlaceholderText(/Finale nationale/), {
      target: { value: "Affiche de la finale" },
    });
    expect(onChange).toHaveBeenCalledWith({ ...saisie, texte_alternatif: "Affiche de la finale" });

    const image = new File(["x"], "affiche.jpg", { type: "image/jpeg" });
    fireEvent.change(container.querySelector("input[type=file]")!, { target: { files: [image] } });
    expect(onFichier).toHaveBeenCalledWith(image);
  });
});
