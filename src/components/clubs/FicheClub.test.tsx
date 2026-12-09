import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  ActivitesDuClub,
  ChiffresDuClub,
  EncadrantsDuClub,
  ForumsDuClub,
} from "./FicheClubPublique";
import { MembresEtBureau } from "./MembresEtBureau";
import { bureau, pointsDuClub } from "@/lib/clubs";
import {
  ErreurApi,
  type ClubFiche,
  type EvenementPublic,
  type ForumResume,
  type MembreFiche,
  type Moi,
  type VieDuClub,
} from "@/lib/api/client";

const api = vi.hoisted(() => ({ chargerMoi: vi.fn(), chargerVieDuClub: vi.fn() }));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const moi: Moi = {
  id: "u-1",
  identifiant: "yawa",
  prenom: "Yawa",
  nom: "M",
  role: "eleve",
  mot_de_passe_provisoire: false,
  masquer_des_classements: false,
};

const evenement = (changements: Partial<EvenementPublic> = {}): EvenementPublic => ({
  id: "ev-1",
  niveau: "club",
  type: "sensibilisation",
  axe_code: null,
  titre: "Atelier lavage des mains",
  objectif: null,
  description: "Démonstration.",
  lieu: "Cour du lycée",
  en_ligne: false,
  lien: null,
  public_vise: null,
  debut: "2027-01-15T09:00:00Z",
  fin: "2027-01-15T11:00:00Z",
  places: null,
  participants: 0,
  complet: false,
  annule: false,
  dre_code: "grand-lome",
  dre: "Grand Lomé",
  club_id: "club-1",
  club: "Club Santé du Lycée",
  etablissement: "Lycée de Tokoin",
  peut_repondre: false,
  ...changements,
});

const forum = (changements: Partial<ForumResume> = {}): ForumResume => ({
  id: "f-1",
  visibilite: "public",
  etat: "ouvert",
  titre: "Le paludisme en saison des pluies",
  axe_code: "sante-environnement",
  club: "Club Santé du Lycée",
  anime_par: null,
  messages: 3,
  participants: 2,
  cree_le: "2026-11-01T08:00:00Z",
  dernier_message_le: null,
  ...changements,
});

const club = (changements: Partial<ClubFiche> = {}): ClubFiche => ({
  id: "club-1",
  nom: "Club Santé du Lycée",
  description: null,
  etablissement: {
    id: "etab-1",
    nom: "Lycée de Tokoin",
    statut: "actif",
    iesg: "IESG Golfe",
    dre_code: "grand-lome",
    dre: "Grand Lomé",
  },
  axes: [],
  statut: "actif",
  actif_le: "2026-10-01T08:00:00Z",
  actualites: [],
  points: 1234.5,
  nombre_membres: 22,
  nombre_encadreurs: 3,
  encadreurs: [{ prenom: "Kossi", nom: "Agbeko", fonction: "enseignant" }],
  evenements_a_venir: [evenement()],
  evenements_passes: [evenement({ id: "ev-2", titre: "Causerie", annule: true })],
  forums: [forum()],
  ...changements,
});

const membre = (changements: Partial<MembreFiche> = {}): MembreFiche => ({
  prenom: "Kofi",
  nom: "Amouzou",
  classe: "2nde",
  president: false,
  poste: null,
  ...changements,
});

async function afficher(element: React.ReactElement) {
  const clientRequetes = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const route = createRootRoute({
    component: () => <QueryClientProvider client={clientRequetes}>{element}</QueryClientProvider>,
  });
  const router = createRouter({
    routeTree: route,
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  render(<RouterProvider router={router} />);
  await act(() => router.load());
}

beforeEach(() => vi.clearAllMocks());

describe("Fiche publique du club (spec 070)", () => {
  it("affiche les points, les effectifs et les encadrants", async () => {
    const fiche = club();
    await afficher(
      <>
        <ChiffresDuClub club={fiche} />
        <EncadrantsDuClub encadreurs={fiche.encadreurs} />
      </>,
    );
    expect(screen.getByText(/^1\s234,5$/)).toBeInTheDocument();
    expect(screen.getByText("22")).toBeInTheDocument();
    expect(screen.getByText("Kossi Agbeko")).toBeInTheDocument();
    expect(screen.getByText("Enseignant ou enseignante")).toBeInTheDocument();
  });

  it("compte les demi-points d'un club", () => {
    expect(pointsDuClub(0)).toBe("0");
    expect(pointsDuClub(20)).toBe("20");
    expect(pointsDuClub(7.5)).toBe("7,5");
  });

  it("liste les activités à venir et passées avec un lien vers l'agenda du club", async () => {
    await afficher(<ActivitesDuClub club={club()} />);
    expect(screen.getByRole("link", { name: /Atelier lavage des mains/ })).toHaveAttribute(
      "href",
      "/agenda/ev-1",
    );
    expect(screen.getByText("Annulé")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /dans l'agenda/ })).toHaveAttribute(
      "href",
      "/agenda?club=club-1",
    );
  });

  it("dit quand un club n'a encore ni encadrant, ni activité, ni forum", async () => {
    const vide = club({
      encadreurs: [],
      evenements_a_venir: [],
      evenements_passes: [],
      forums: [],
    });
    await afficher(
      <>
        <EncadrantsDuClub encadreurs={vide.encadreurs} />
        <ActivitesDuClub club={vide} />
        <ForumsDuClub forums={vide.forums} />
      </>,
    );
    expect(screen.getByText(/Aucun encadrant/)).toBeInTheDocument();
    expect(screen.getByText(/pas encore d'activité publiée/)).toBeInTheDocument();
    expect(screen.getByText(/Aucun forum public/)).toBeInTheDocument();
  });

  it("mène aux forums publics", async () => {
    await afficher(<ForumsDuClub forums={[forum(), forum({ id: "f-2", etat: "clos" })]} />);
    const liens = screen.getAllByRole("link");
    expect(liens[0]).toHaveAttribute("href", "/forums/f-1");
    expect(within(liens[1]!).getByText(/Fermé/)).toBeInTheDocument();
  });
});

describe("Membres et bureau (spec 070, ADR-0022)", () => {
  it("invite un visiteur à se connecter sans rien demander à l'API", async () => {
    api.chargerMoi.mockResolvedValue(null);
    await afficher(<MembresEtBureau clubId="club-1" />);
    expect(await screen.findByText(/Connecte-toi pour voir ses membres/)).toBeInTheDocument();
    expect(api.chargerVieDuClub).not.toHaveBeenCalled();
  });

  it("montre le bureau, les membres et les forums privés au cercle du club", async () => {
    api.chargerMoi.mockResolvedValue(moi);
    const vie: VieDuClub = {
      membres: [
        membre(),
        membre({
          prenom: "Yawa",
          nom: "Mensah",
          classe: "1re",
          poste: "secretaire_general",
          intitule: "Secrétaire générale",
          rang: 2,
        }),
        membre({
          prenom: "Zoé",
          nom: "Lawson",
          classe: "tle",
          president: true,
          intitule: "Présidente",
          rang: 0,
        }),
      ],
      forums_prives: [forum({ id: "f-9", visibilite: "prive", titre: "Préparer la journée" })],
    };
    api.chargerVieDuClub.mockResolvedValue(vie);
    await afficher(<MembresEtBureau clubId="club-1" />);

    // Au bureau, puis sur la ligne du membre.
    expect(await screen.findAllByText("Présidente")).toHaveLength(2);
    expect(screen.getAllByText("Secrétaire générale")).toHaveLength(2);
    expect(screen.queryByText(/pas de président/)).not.toBeInTheDocument();
    expect(screen.getAllByText("Kofi Amouzou")).toHaveLength(1);
    expect(screen.getAllByText("Terminale").length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: /Préparer la journée/ })).toHaveAttribute(
      "href",
      "/mon-club/forums/f-9",
    );
    expect(api.chargerVieDuClub).toHaveBeenCalledWith("club-1");
  });

  it("répond par une phrase à qui n'est pas du club", async () => {
    api.chargerMoi.mockResolvedValue(moi);
    api.chargerVieDuClub.mockRejectedValue(new ErreurApi(404, "Ce club est introuvable."));
    await afficher(<MembresEtBureau clubId="club-1" />);
    expect(await screen.findByText(/ne sont visibles que des membres du club/)).toBeInTheDocument();
  });

  it("invite à se reconnecter quand la session a expiré", async () => {
    api.chargerMoi.mockResolvedValue(moi);
    api.chargerVieDuClub.mockRejectedValue(new ErreurApi(401, "Connecte-toi."));
    await afficher(<MembresEtBureau clubId="club-1" />);
    expect(await screen.findByText(/Connecte-toi pour voir ses membres/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Me connecter" })).toHaveAttribute(
      "href",
      "/connexion?redirection=%2Fclubs%2Fclub-1",
    );
  });

  it("dit quand le bureau n'a pas de président", async () => {
    api.chargerMoi.mockResolvedValue(moi);
    api.chargerVieDuClub.mockResolvedValue({
      membres: [membre({ poste: "tresorier_general", intitule: "Trésorier général", rang: 4 })],
      forums_prives: [],
    } satisfies VieDuClub);
    await afficher(<MembresEtBureau clubId="club-1" />);
    expect(await screen.findByText(/pas de président/)).toBeInTheDocument();
  });

  it("signale une liste indisponible quand l'API ne répond pas", async () => {
    api.chargerMoi.mockResolvedValue(moi);
    api.chargerVieDuClub.mockRejectedValue(new ErreurApi(503, "Service indisponible."));
    await afficher(<MembresEtBureau clubId="club-1" />);
    expect(await screen.findByText(/Liste indisponible/)).toBeInTheDocument();
  });

  it("range le bureau : président d'abord, puis l'ordre des postes", () => {
    const rangs = bureau([
      membre({ prenom: "A", poste: "tresorier_general", rang: 4 }),
      membre({ prenom: "B" }),
      membre({ prenom: "C", president: true, rang: 0 }),
      membre({ prenom: "D", poste: "vice_president", rang: 1 }),
    ]).map((x) => x.prenom);
    expect(rangs).toEqual(["C", "D", "A"]);
  });
});
