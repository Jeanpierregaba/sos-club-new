import { fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { EntreeJournal } from "@/lib/api/client";

import { FicheJournal } from "./FicheJournal";

const chargerEntreeJournal = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api/client", () => ({ chargerEntreeJournal }));
vi.mock("@tanstack/react-router", () => ({
  Link: ({ to, children }: { to: string; children: ReactNode }) => <a href={to}>{children}</a>,
}));

const ID = "0b7c6a52-6f1e-4c8a-9d3b-2a1e5f4c3d21";
const AMA = "44444444-4444-4444-8444-444444444444";
const AFI = "55555555-5555-4555-8555-555555555555";
const CLUB = "66666666-6666-4666-8666-666666666666";
const ETAB = "77777777-7777-4777-8777-777777777777";

const entree = (champs: Partial<EntreeJournal> = {}): EntreeJournal => ({
  id: ID,
  quand: "2026-12-18T10:00:00Z",
  auteur_id: AFI,
  auteur_libelle: "Afi Dossou (afi)",
  auteur_profil: "encadreur",
  action: "adhesion_validee",
  cible_type: "adhesion",
  cible_id: "88888888-8888-4888-8888-888888888888",
  cible_libelle: null,
  perimetre: "LOM",
  details: { club_id: CLUB, avant: { statut: "demandee" }, apres: { statut: "validee" } },
  concerne: {
    id: AMA,
    profil: "eleve",
    libelle: "Ama Mensah (ama)",
    identifiant: "ama",
    pseudonyme: "Ama du Golfe",
    efface: false,
  },
  club: { id: CLUB, nom: "Club Santé Lumière" },
  etablissement: { id: ETAB, nom: "Lycée de Lomé" },
  iesg: { id: "99999999-9999-4999-8999-999999999999", nom: "Lomé-Est" },
  dre: { code: "LOM", nom: "Golfe-Lomé" },
  references: { [CLUB]: "Club Santé Lumière" },
  adresse_ip: null,
  ...champs,
});

class Erreur404 extends Error {
  statut = 404;
}

describe("FicheJournal", () => {
  // Entre accolades : une fonction rendue par `beforeEach` serait appelée après chaque test.
  beforeEach(() => {
    chargerEntreeJournal.mockReset();
  });

  it("montre l'auteur, la personne concernée, le lieu et les modifications", async () => {
    chargerEntreeJournal.mockResolvedValue(entree());
    render(<FicheJournal id={ID} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(
      await screen.findByRole("heading", { name: "Affiliation confirmée" }),
    ).toBeInTheDocument();
    expect(chargerEntreeJournal).toHaveBeenCalledWith(ID);
    expect(screen.getByText("Afi Dossou (afi)")).toBeInTheDocument();
    expect(screen.getByText("Ama Mensah (ama)")).toBeInTheDocument();
    expect(screen.getByText(/pseudonyme Ama du Golfe/)).toBeInTheDocument();
    expect(screen.getByText("Lomé-Est")).toBeInTheDocument();
    // L'identifiant du club se lit par son nom, grâce aux références.
    expect(screen.getAllByText("Club Santé Lumière").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("demandee")).toBeInTheDocument();
    expect(screen.getByText("validee")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Fiche de l'inscrit/ })).toHaveAttribute(
      "href",
      "/admin/inscrits/$id",
    );
    // Sans le droit, l'adresse réseau n'arrive pas : rien ne s'affiche.
    expect(screen.queryByText("Adresse réseau")).toBeNull();
  });

  it("montre l'adresse réseau quand l'API la donne", async () => {
    chargerEntreeJournal.mockResolvedValue(entree({ adresse_ip: "41.207.1.2" }));
    render(<FicheJournal id={ID} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(await screen.findByText("41.207.1.2")).toBeInTheDocument();
  });

  it("les liens filtrent la liste", async () => {
    chargerEntreeJournal.mockResolvedValue(entree());
    const onFiltrer = vi.fn();
    render(<FicheJournal id={ID} onFermer={vi.fn()} onFiltrer={onFiltrer} />);
    fireEvent.click(await screen.findByRole("button", { name: /Toutes ses opérations/ }));
    expect(onFiltrer).toHaveBeenLastCalledWith({ auteur: AFI });
    fireEvent.click(screen.getByRole("button", { name: /Toutes les opérations le concernant/ }));
    expect(onFiltrer).toHaveBeenLastCalledWith({ concerne: AMA });
    fireEvent.click(screen.getByRole("button", { name: "Lycée de Lomé" }));
    expect(onFiltrer).toHaveBeenLastCalledWith({ etablissement: ETAB });
  });

  it("une autre opération ne montre jamais, même un instant, la précédente", async () => {
    const AUTRE = "11111111-1111-4111-8111-111111111111";
    chargerEntreeJournal.mockResolvedValueOnce(entree());
    const { rerender } = render(<FicheJournal id={ID} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(
      await screen.findByText("Club Santé Lumière", { selector: "button" }),
    ).toBeInTheDocument();

    chargerEntreeJournal.mockReturnValueOnce(new Promise(() => {}));
    rerender(<FicheJournal id={AUTRE} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(screen.getByText("Chargement…")).toBeInTheDocument();
    expect(screen.queryByText("Club Santé Lumière", { selector: "button" })).toBeNull();
  });

  it("un identifiant dans un détail imbriqué se lit par son nom", async () => {
    chargerEntreeJournal.mockResolvedValue(
      entree({ details: { laureats: [{ club_id: CLUB, rang: 1 }] } }),
    );
    render(<FicheJournal id={ID} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(await screen.findByText(/club : Club Santé Lumière/)).toBeInTheDocument();
  });

  it("un compte effacé ne montre ni nom ni lien", async () => {
    chargerEntreeJournal.mockResolvedValue(
      entree({
        concerne: {
          id: AMA,
          profil: "eleve",
          libelle: null,
          identifiant: null,
          pseudonyme: null,
          efface: true,
        },
      }),
    );
    render(<FicheJournal id={ID} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(await screen.findByText("Compte effacé")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Fiche de l'inscrit/ })).toBeNull();
  });

  it("une opération sans auteur est dite automatique", async () => {
    chargerEntreeJournal.mockResolvedValue(
      entree({ auteur_id: null, auteur_libelle: null, auteur_profil: null }),
    );
    render(<FicheJournal id={ID} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(await screen.findByText("Opération automatique, sans auteur.")).toBeInTheDocument();
  });

  it("une opération inconnue le dit", async () => {
    chargerEntreeJournal.mockRejectedValue(new Erreur404());
    render(<FicheJournal id={ID} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(await screen.findByText("Cette opération n'existe pas.")).toBeInTheDocument();
  });

  it("une panne propose de réessayer", async () => {
    chargerEntreeJournal.mockRejectedValue(new Error("réseau"));
    render(<FicheJournal id={ID} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(await screen.findByText(/Réessaie dans un instant/)).toBeInTheDocument();
  });

  it("fermée sans identifiant, elle ne charge rien", () => {
    render(<FicheJournal id={undefined} onFermer={vi.fn()} onFiltrer={vi.fn()} />);
    expect(chargerEntreeJournal).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
