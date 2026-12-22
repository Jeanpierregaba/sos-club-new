import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { FicheClub } from "@/components/admin/SuiviClubs";
import * as api from "@/lib/api/client";
import type { ClubSuivi, FicheSuivi } from "@/lib/api/client";

vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  adminFicheSuivi: vi.fn(),
  adminMembresDuClub: vi.fn(),
  adminRetirerMembre: vi.fn(),
  adminAnnulerRetrait: vi.fn(),
}));

const CLUB = {
  id: "c1",
  nom: "Club Santé Tokoin",
  etablissement: "Lycée de Tokoin",
  iesg: "Lomé-Est",
  dre: "Grand Lomé",
  region: "Maritime",
  statut: "actif",
  nb_encadreurs: 3,
  nb_eleves: 2,
} as ClubSuivi;

const FICHE = {
  club: CLUB,
  declare_note: null,
  declare_le: null,
  president_pseudonyme: "Aigle Studieux",
  encadreurs: [],
  eleves: [
    { pseudonyme: "Aigle Studieux", classe: "seconde" },
    { pseudonyme: "Perle Tranquille", classe: "seconde" },
  ],
  journal: [],
  signalements: [],
  sans_encadreur: false,
  version: 1,
} as FicheSuivi;

const MEMBRES = {
  membres: [
    {
      id: "a1",
      pseudonyme: "Aigle Studieux",
      depuis: "2026-10-01",
      president: true,
      version: 1,
      retrait_demande: false,
      retrait_par_moi: false,
    },
    {
      id: "a2",
      pseudonyme: "Perle Tranquille",
      depuis: "2026-10-01",
      president: false,
      version: 3,
      retrait_demande: false,
      retrait_par_moi: false,
    },
  ],
  encadreurs: [],
};

describe("FicheClub, retrait d'un élève par l'équipe (spec 064)", () => {
  beforeEach(() => {
    vi.mocked(api.adminFicheSuivi).mockResolvedValue(FICHE);
    vi.mocked(api.adminMembresDuClub).mockResolvedValue(MEMBRES);
    vi.mocked(api.adminRetirerMembre).mockResolvedValue({
      ...FICHE,
      eleves: FICHE.eleves.slice(0, 1),
    });
  });

  it("n'offre pas la liste des membres sans le droit de décider", async () => {
    render(<FicheClub club={CLUB} decideur={false} onFermer={() => {}} />);
    await screen.findByText(/Élèves pris en compte/);
    expect(screen.queryByRole("button", { name: /Membres/ })).not.toBeInTheDocument();
  });

  it("retire un élève avec un motif, jamais le président", async () => {
    render(<FicheClub club={CLUB} decideur onFermer={() => {}} />);
    fireEvent.click(await screen.findByRole("button", { name: /Membres/ }));

    const liste = await screen.findByText(/Membres confirmés \(2\)/);
    const bloc = liste.parentElement as HTMLElement;
    expect(within(bloc).getAllByRole("button", { name: /Retirer du club/ })).toHaveLength(1);

    fireEvent.click(within(bloc).getByRole("button", { name: /Retirer du club/ }));
    const dialogue = await screen.findByRole("dialog", {
      name: /Retirer Perle Tranquille du club/,
    });
    fireEvent.change(within(dialogue).getByRole("textbox"), { target: { value: "Parti" } });
    fireEvent.click(within(dialogue).getByRole("button", { name: "Retirer du club" }));
    expect(await within(dialogue).findByText(/au moins 10 caractères/)).toBeInTheDocument();
    expect(api.adminRetirerMembre).not.toHaveBeenCalled();

    fireEvent.change(within(dialogue).getByRole("textbox"), {
      target: { value: "Parti dans un autre lycée" },
    });
    fireEvent.click(within(dialogue).getByRole("button", { name: "Retirer du club" }));
    await waitFor(() =>
      expect(api.adminRetirerMembre).toHaveBeenCalledWith(
        "c1",
        "a2",
        3,
        "Parti dans un autre lycée",
      ),
    );
  });

  it("sans le droit de valider, demande le retrait, puis l'annule", async () => {
    render(<FicheClub club={CLUB} decideur retraitDirect={false} onFermer={() => {}} />);
    fireEvent.click(await screen.findByRole("button", { name: /Membres/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Retirer du club/ }));
    const dialogue = await screen.findByRole("dialog");
    expect(within(dialogue).getByText(/l'élève reste membre/)).toBeInTheDocument();
    expect(
      within(dialogue).getByRole("button", { name: "Demander le retrait" }),
    ).toBeInTheDocument();
    fireEvent.click(within(dialogue).getByRole("button", { name: "Annuler" }));

    // Une fois demandé, le retrait se voit sur la ligne, et seul son auteur peut l'annuler.
    const [president, perle] = MEMBRES.membres;
    vi.mocked(api.adminMembresDuClub).mockResolvedValue({
      ...MEMBRES,
      membres: [president!, { ...perle!, retrait_demande: true, retrait_par_moi: true }],
    });
    vi.mocked(api.adminAnnulerRetrait).mockResolvedValue(FICHE);
    render(<FicheClub club={CLUB} decideur retraitDirect={false} onFermer={() => {}} />);
    const boutons = await screen.findAllByRole("button", { name: /Membres/ });
    fireEvent.click(boutons.at(-1)!);
    expect(await screen.findByText("Retrait demandé")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Annuler ma demande" }));
    await waitFor(() => expect(api.adminAnnulerRetrait).toHaveBeenCalledWith("c1", "a2"));
  });
});
