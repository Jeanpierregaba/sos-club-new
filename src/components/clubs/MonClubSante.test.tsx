import { QueryClient } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { EspaceClubSante, ResumeClubSante } from "./MonClubSante";
import type { AffiliationsDuClub, MonClubSante } from "@/lib/api/client";

const api = vi.hoisted(() => ({
  deciderAffiliation: vi.fn(),
  signalerDesistement: vi.fn(),
  designerPresident: vi.fn(),
  attribuerPoste: vi.fn(),
  retirerPoste: vi.fn(),
  annulerRetraitAffiliation: vi.fn(),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const club = (changements: Partial<MonClubSante> = {}): MonClubSante => ({
  id: "club-1",
  nom: "Club Santé — Lycée de Tokoin I",
  etablissement: {
    id: "etab-1",
    nom: "Lycée de Tokoin I",
    statut: "actif",
    iesg: "IESG Golfe",
    dre_code: "grand-lome",
    dre: "Grand Lomé",
    region: "Maritime",
  },
  statut: "en_constitution",
  actif_le: null,
  regularisation_jusquau: null,
  declare_terrain: false,
  seuils: { encadreurs: 3, eleves: 21, delai_jours: 15 },
  nb_encadreurs: 2,
  nb_eleves: 20,
  a_confirmer: 1,
  equipe: [
    {
      utilisateur_id: "moi",
      prenom: "Afi",
      nom: "Mensah",
      fonction: "enseignant",
      moi: true,
      signalement_en_attente: false,
    },
    {
      utilisateur_id: "kossi",
      prenom: "Kossi",
      nom: "Adjo",
      fonction: "sante",
      moi: false,
      signalement_en_attente: false,
    },
  ],
  president_pseudonyme: null,
  president_prenom: null,
  president_nom: null,
  president_intitule: "Président/e",
  postes: [
    { poste: "vice_president", groupe: "direction", intitule: "Vice-président/e" },
    { poste: "secretaire_general", groupe: "direction", intitule: "Secrétaire général/e" },
    { poste: "tresorier_general", groupe: "direction", intitule: "Trésorier/e général/e" },
    {
      poste: "coordonnateur_axe_1",
      groupe: "coordination",
      intitule: "Coordonnateur/trice Axe 1 · Génie Imhotep",
    },
    { poste: "conseiller", groupe: "conseil", intitule: "Conseiller/e" },
  ],
  bureau: [],
  mes_signalements: [],
  ...changements,
});

const affiliations: AffiliationsDuClub = {
  a_confirmer: [
    {
      id: "a-1",
      prenom: "Kofi",
      nom: "Zinsou",
      pseudonyme: "KofiQuiz",
      classe: "2nde",
      etat: "en_attente_validation",
      demande_le: "2026-11-10T08:00:00Z",
      depuis: null,
      president: false,
      poste: null,
      retrait_demande: false,
      retrait_par_moi: false,
      version: 1,
    },
  ],
  confirmees: [
    {
      id: "a-2",
      prenom: "Ama",
      nom: "Mensah",
      pseudonyme: "AmaSante",
      classe: "1re",
      etat: "active",
      demande_le: "2026-11-01T08:00:00Z",
      depuis: "2026-11-02T08:00:00Z",
      president: false,
      poste: null,
      retrait_demande: false,
      retrait_par_moi: false,
      version: 2,
    },
  ],
};

async function afficher(element: React.ReactElement) {
  const route = createRootRoute({ component: () => element });
  const router = createRouter({
    routeTree: route,
    history: createMemoryHistory({ initialEntries: ["/"] }),
    context: { queryClient: new QueryClient() },
  });
  render(<RouterProvider router={router} />);
  await act(() => router.load());
}

const rafraichir = vi.fn().mockResolvedValue(undefined);

beforeEach(() => vi.clearAllMocks());

describe("ResumeClubSante", () => {
  it("montre les effectifs par rapport aux seuils et les élèves à confirmer", async () => {
    await afficher(<ResumeClubSante club={club()} />);
    expect(screen.getByRole("progressbar", { name: "Encadrants" })).toHaveAttribute(
      "aria-valuenow",
      "2",
    );
    expect(screen.getByText("20 / 21")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /1 élève à confirmer/ })).toBeInTheDocument();
  });
});

describe("EspaceClubSante", () => {
  it("confirme un élève d'un clic", async () => {
    api.deciderAffiliation.mockResolvedValue(affiliations);
    await afficher(
      <EspaceClubSante club={club()} affiliations={affiliations} onRafraichir={rafraichir} />,
    );

    // Spec 071 : l'encadrant voit le prénom et le nom, puis la classe et le pseudonyme.
    expect(screen.getByText("Kofi Zinsou")).toBeInTheDocument();
    expect(screen.getByText(/2nde · pseudo KofiQuiz/)).toBeInTheDocument();
    await act(async () =>
      fireEvent.click(screen.getByRole("button", { name: "Confirmer Kofi Zinsou" })),
    );

    expect(api.deciderAffiliation).toHaveBeenCalledWith("a-1", "confirmer", 1);
    expect(rafraichir).toHaveBeenCalled();
  });

  it("signale le départ d'un autre encadrant avec un motif, jamais le sien", async () => {
    api.signalerDesistement.mockResolvedValue({});
    await afficher(
      <EspaceClubSante club={club()} affiliations={affiliations} onRafraichir={rafraichir} />,
    );

    expect(screen.getAllByRole("button", { name: /Signaler un départ/ })).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: /Signaler un départ/ }));
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "Muté à Kara." } });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Signaler" })));

    expect(api.signalerDesistement).toHaveBeenCalledWith("kossi", "Muté à Kara.");
  });

  it("ne désigne un premier président que si le club est actif", async () => {
    await afficher(
      <EspaceClubSante club={club()} affiliations={affiliations} onRafraichir={rafraichir} />,
    );
    expect(screen.queryByRole("button", { name: /un président/ })).not.toBeInTheDocument();
    expect(screen.getByText(/dès que le club sera actif/)).toBeInTheDocument();
  });

  it("désigne un élève confirmé comme président d'un club actif", async () => {
    api.designerPresident.mockResolvedValue(club());
    await afficher(
      <EspaceClubSante
        club={club({ statut: "actif", nb_encadreurs: 3, nb_eleves: 21 })}
        affiliations={affiliations}
        onRafraichir={rafraichir}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Désigner un président" }));
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "a-2" } });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Désigner" })));

    expect(api.designerPresident).toHaveBeenCalledWith("a-2");
    expect(rafraichir).toHaveBeenCalled();
  });

  it("attribue et retire un poste, sans proposer le président ni un élève déjà en poste", async () => {
    const eleve = affiliations.confirmees[0]!;
    await afficher(
      <EspaceClubSante
        club={club({
          statut: "actif",
          president_pseudonyme: "ZoéLa",
          president_prenom: "Zoé",
          president_nom: "Lawson",
          president_intitule: "Présidente",
          bureau: [
            {
              poste: "tresorier_general",
              intitule: "Trésorier général",
              pseudonyme: "YaoY",
              prenom: "Yao",
              nom: "Akakpo",
              affiliation_id: "a-3",
            },
          ],
        })}
        affiliations={{
          a_confirmer: [],
          confirmees: [
            {
              ...eleve,
              id: "a-1",
              prenom: "Zoé",
              nom: "Lawson",
              president: true,
              intitule: "Présidente",
            },
            eleve,
            {
              ...eleve,
              id: "a-3",
              prenom: "Yao",
              nom: "Akakpo",
              poste: "tresorier_general",
              intitule: "Trésorier général",
            },
          ],
        }}
        onRafraichir={rafraichir}
      />,
    );

    // Spec 071 : le président et le bureau sont nommés par leur prénom et leur nom.
    expect(screen.getAllByText("Zoé Lawson").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Yao Akakpo").length).toBeGreaterThan(0);
    // Spec 072 : trois groupes, et l'intitulé accordé à son titulaire.
    for (const groupe of ["Direction", "Coordination des axes", "Conseil"]) {
      expect(screen.getByRole("region", { name: groupe })).toBeInTheDocument();
    }
    expect(
      within(screen.getByRole("region", { name: "Coordination des axes" })).getByText(
        "Coordonnateur/trice Axe 1 · Génie Imhotep",
      ),
    ).toBeInTheDocument();
    expect(screen.getAllByText("Présidente").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Trésorier général")).toHaveLength(2);

    fireEvent.click(screen.getByRole("button", { name: "Attribuer : Secrétaire général/e" }));
    expect(screen.getAllByRole("option").map((o) => o.getAttribute("value"))).toEqual(["", "a-2"]);
    expect(screen.getByRole("option", { name: "Ama Mensah (1re, AmaSante)" })).toBeInTheDocument();
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "a-2" } });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Attribuer" })));
    expect(api.attribuerPoste).toHaveBeenCalledWith("secretaire_general", "a-2");

    await act(async () =>
      fireEvent.click(screen.getByRole("button", { name: "Retirer : Trésorier/e général/e" })),
    );
    expect(api.retirerPoste).toHaveBeenCalledWith("tresorier_general");
  });

  it("montre un retrait en attente de l'équipe et permet de l'annuler", async () => {
    api.annulerRetraitAffiliation.mockResolvedValue(affiliations);
    const ama = { ...affiliations.confirmees[0]!, retrait_demande: true, retrait_par_moi: true };
    await afficher(
      <EspaceClubSante
        club={club()}
        affiliations={{ ...affiliations, confirmees: [ama] }}
        onRafraichir={rafraichir}
      />,
    );

    expect(screen.getByText(/Retrait demandé : en attente de l'équipe/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retirer Ama Mensah" })).not.toBeInTheDocument();
    await act(async () =>
      fireEvent.click(screen.getByRole("button", { name: "Annuler le retrait de Ama Mensah" })),
    );

    expect(api.annulerRetraitAffiliation).toHaveBeenCalledWith("a-2");
    expect(rafraichir).toHaveBeenCalled();
  });
});
