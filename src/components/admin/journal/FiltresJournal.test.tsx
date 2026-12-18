import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { DreAnnuaire } from "@/lib/api/client";

import { FiltresJournal } from "./FiltresJournal";

const chercherEtablissements = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api/client", () => ({ chercherEtablissements }));

const IESG_LOME = "11111111-1111-4111-8111-111111111111";
const IESG_KARA = "22222222-2222-4222-8222-222222222222";
const ETAB = "33333333-3333-4333-8333-333333333333";
const annuaire = [
  {
    code: "LOM",
    nom: "Golfe-Lomé",
    nom_complet: "DRE Golfe-Lomé",
    nb_etablissements: 1,
    iesg: [{ id: IESG_LOME, nom: "Lomé-Est", zone: null, nb_etablissements: 1 }],
  },
  {
    code: "KAR",
    nom: "Kara",
    nom_complet: "DRE Kara",
    nb_etablissements: 1,
    iesg: [{ id: IESG_KARA, nom: "Kozah", zone: null, nb_etablissements: 1 }],
  },
] as DreAnnuaire[];

describe("FiltresJournal", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    chercherEtablissements.mockReset();
  });
  afterEach(() => vi.useRealTimers());

  it("cherche 300 ms après la dernière frappe, et pas pour une seule lettre", () => {
    const onChange = vi.fn();
    render(<FiltresJournal recherche={{}} annuaire={annuaire} onChange={onChange} />);
    const champ = screen.getByLabelText("Rechercher dans le journal");
    fireEvent.change(champ, { target: { value: "K" } });
    act(() => vi.advanceTimersByTime(400));
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.change(champ, { target: { value: "Kof" } });
    act(() => vi.advanceTimersByTime(200));
    fireEvent.change(champ, { target: { value: "Kofi" } });
    act(() => vi.advanceTimersByTime(299));
    expect(onChange).not.toHaveBeenCalled();
    act(() => vi.advanceTimersByTime(1));
    expect(onChange).toHaveBeenCalledExactlyOnceWith({ q: "Kofi" });
  });

  it("Entrée lance la recherche tout de suite", () => {
    const onChange = vi.fn();
    render(<FiltresJournal recherche={{}} annuaire={annuaire} onChange={onChange} />);
    const champ = screen.getByLabelText("Rechercher dans le journal");
    fireEvent.change(champ, { target: { value: "Éklou" } });
    fireEvent.keyDown(champ, { key: "Enter" });
    expect(onChange).toHaveBeenCalledWith({ q: "Éklou" });
  });

  it("l'IESG se limite à la DRE choisie, et changer de DRE l'efface", () => {
    const onChange = vi.fn();
    render(
      <FiltresJournal
        recherche={{ dre: "KAR", iesg: IESG_KARA }}
        annuaire={annuaire}
        onChange={onChange}
      />,
    );
    const iesg = screen.getByLabelText("IESG");
    expect([...iesg.querySelectorAll("option")].map((o) => o.textContent)).toEqual([
      "Toutes les IESG",
      "Kozah",
    ]);
    fireEvent.change(screen.getByLabelText("DRE"), { target: { value: "LOM" } });
    expect(onChange).toHaveBeenCalledWith({
      dre: "LOM",
      iesg: undefined,
      etablissement: undefined,
      etablissement_nom: undefined,
    });
  });

  it("une catégorie ne garde pas une action d'une autre catégorie", () => {
    const onChange = vi.fn();
    render(
      <FiltresJournal
        recherche={{ action: "adhesion_validee" }}
        annuaire={annuaire}
        onChange={onChange}
      />,
    );
    fireEvent.change(screen.getByLabelText("Catégorie"), { target: { value: "genie" } });
    expect(onChange).toHaveBeenCalledWith({ categorie: "genie", action: undefined });
  });

  it("montre chaque filtre en pastille, et « Tout effacer » les retire tous", () => {
    const onChange = vi.fn();
    render(
      <FiltresJournal
        recherche={{
          q: "Kofi",
          profil_concerne: "eleve",
          dre: "KAR",
          iesg: IESG_KARA,
          etablissement: ETAB,
          etablissement_nom: "Lycée de Kara",
          auteur: ETAB,
        }}
        annuaire={annuaire}
        noms={{ auteur: "Afi Dossou (afi)" }}
        onChange={onChange}
      />,
    );
    const pastilles = screen.getByRole("list", { name: "Filtres actifs" });
    for (const texte of [
      "« Kofi »",
      "Concerné : Élève",
      "DRE Kara",
      "IESG Kozah",
      "Lycée de Kara",
      "Opérations de Afi Dossou (afi)",
    ])
      expect(pastilles).toHaveTextContent(texte);

    fireEvent.click(screen.getByRole("button", { name: "Retirer le filtre IESG Kozah" }));
    expect(onChange).toHaveBeenLastCalledWith({
      iesg: undefined,
      etablissement: undefined,
      etablissement_nom: undefined,
    });

    fireEvent.click(screen.getByRole("button", { name: "Tout effacer" }));
    expect(onChange).toHaveBeenLastCalledWith(
      expect.objectContaining({
        q: undefined,
        profil_concerne: undefined,
        dre: undefined,
        iesg: undefined,
        etablissement: undefined,
        auteur: undefined,
      }),
    );
  });

  it("le bouton des filtres repliés dit combien sont actifs", () => {
    render(
      <FiltresJournal
        recherche={{ dre: "KAR", profil_concerne: "eleve", q: "Kofi" }}
        annuaire={annuaire}
        onChange={vi.fn()}
      />,
    );
    const bouton = screen.getByRole("button", { name: "Filtres (2)" });
    expect(bouton).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(bouton);
    expect(bouton).toHaveAttribute("aria-expanded", "true");
  });

  it("sans filtre, aucune pastille", () => {
    render(<FiltresJournal recherche={{}} annuaire={annuaire} onChange={vi.fn()} />);
    expect(screen.queryByRole("list", { name: "Filtres actifs" })).toBeNull();
  });

  it("cherche l'établissement dans l'IESG choisie", async () => {
    chercherEtablissements.mockResolvedValue([
      {
        id: ETAB,
        nom: "Lycée de Kara",
        type: "lycee",
        iesg_id: IESG_KARA,
        iesg: "Kozah",
        dre_code: "KAR",
        dre: "Kara",
      },
    ]);
    const onChange = vi.fn();
    render(
      <FiltresJournal
        recherche={{ dre: "KAR", iesg: IESG_KARA }}
        annuaire={annuaire}
        onChange={onChange}
      />,
    );
    fireEvent.change(screen.getByLabelText("Établissement"), { target: { value: "Lyc" } });
    await act(async () => vi.advanceTimersByTimeAsync(300));
    expect(chercherEtablissements).toHaveBeenCalledWith({
      recherche: "Lyc",
      dre: "KAR",
      iesg: IESG_KARA,
    });
    fireEvent.click(screen.getByRole("button", { name: /Lycée de Kara/ }));
    expect(onChange).toHaveBeenCalledWith({
      etablissement: ETAB,
      etablissement_nom: "Lycée de Kara",
    });
  });
});
