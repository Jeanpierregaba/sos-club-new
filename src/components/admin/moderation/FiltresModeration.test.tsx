import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { AxePublic, DreAnnuaire } from "@/lib/api/client";
import type { RechercheModeration } from "@/lib/moderation";

import { FiltresModeration } from "./FiltresModeration";

vi.mock("@/lib/api/client", () => ({ chercherEtablissements: vi.fn() }));

const LOME = "11111111-1111-4111-8111-111111111111";
const KARA = "22222222-2222-4222-8222-222222222222";
const annuaire = [
  { code: "golfe", nom: "Golfe", iesg: [{ id: LOME, nom: "Lomé-Est" }] },
  { code: "kara", nom: "Kara", iesg: [{ id: KARA, nom: "Kozah" }] },
] as unknown as DreAnnuaire[];
const axes = [{ code: "hygiene", libelle: "Hygiène" }] as unknown as AxePublic[];

function afficher(recherche: RechercheModeration = {}, dreImposee: string | null = null) {
  const onChange = vi.fn();
  render(
    <FiltresModeration
      recherche={recherche}
      axes={axes}
      annuaire={annuaire}
      dreImposee={dreImposee}
      nomEtablissement={null}
      total={2}
      onChange={onChange}
    />,
  );
  return onChange;
}
const options = (libelle: string) =>
  within(screen.getByLabelText(libelle))
    .getAllByRole("option")
    .map((o) => o.textContent);

describe("FiltresModeration", () => {
  it("inverse l'ordre, du plus récent au plus ancien par défaut", () => {
    const onChange = afficher();
    fireEvent.click(screen.getByRole("button", { name: /Du plus récent au plus ancien/ }));
    expect(onChange).toHaveBeenCalledWith({ ordre: "ancien" });
  });

  it("revient à l'ordre par défaut", () => {
    const onChange = afficher({ ordre: "ancien" });
    fireEvent.click(screen.getByRole("button", { name: /Du plus ancien au plus récent/ }));
    expect(onChange).toHaveBeenCalledWith({ ordre: undefined });
  });

  it("ne propose que les types de l'onglet", () => {
    afficher({ etat: "automatiques" });
    expect(options("Type de contenu")).toEqual([
      "Tous les contenus",
      "Commentaires",
      "Partages déclarés",
    ]);
    expect(screen.queryByLabelText("Axe")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Photos")).not.toBeInTheDocument();
  });

  it("changer de DRE oublie l'IESG et l'établissement", () => {
    const onChange = afficher({ dre: "golfe", iesg: LOME });
    fireEvent.change(screen.getByLabelText("DRE"), { target: { value: "kara" } });
    expect(onChange).toHaveBeenCalledWith({
      dre: "kara",
      iesg: undefined,
      etablissement: undefined,
    });
  });

  it("un collaborateur régional ne choisit que dans sa DRE", () => {
    afficher({}, "kara");
    expect(screen.queryByLabelText("DRE")).not.toBeInTheDocument();
    expect(options("IESG")).toEqual(["Toutes les IESG", "Kozah"]);
  });

  it("montre les filtres actifs et les efface, sans toucher à l'onglet ni au tri", () => {
    const onChange = afficher({
      etat: "publie",
      ordre: "ancien",
      q: "eau",
      profil: "eleve",
      photos: "avec",
      du: "2026-12-01",
    });
    const pastilles = within(screen.getByRole("list", { name: "Filtres actifs" }));
    expect(pastilles.getByText("« eau »")).toBeInTheDocument();
    expect(pastilles.getByText("Auteur : Élève")).toBeInTheDocument();
    expect(pastilles.getByText("Depuis le 2026-12-01")).toBeInTheDocument();
    // La recherche reste visible sur un téléphone : trois filtres sont repliés.
    expect(screen.getByRole("button", { name: "Filtres (3)" })).toBeInTheDocument();
    fireEvent.click(pastilles.getByRole("button", { name: "Tout effacer" }));
    expect(onChange).toHaveBeenCalledWith({
      q: undefined,
      profil: undefined,
      photos: undefined,
      du: undefined,
      au: undefined,
    });
  });
});
