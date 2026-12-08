import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { FicheInscription } from "./FicheInscription";
import type { FicheGenie, VueGenieClub } from "@/lib/api/client";

const api = vi.hoisted(() => ({
  enregistrerGenieClub: vi.fn(),
  envoyerGenieClub: vi.fn(),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const membres = Array.from({ length: 8 }, (_, i) => ({
  eleve_id: `e${i + 1}`,
  nom: `Nom${i + 1}`,
  prenoms: `Prenom${i + 1}`,
  classe: "2nde",
  pseudonyme: `Joueur ${i + 1}`,
}));

const vueDe = (changements: Partial<VueGenieClub> = {}): VueGenieClub => ({
  edition: {
    id: "ed2",
    numero: 2,
    annee_scolaire: "2026-2027",
    inscriptions_du: "2026-12-01",
    inscriptions_au: "2027-01-31",
    coup_envoi: "2027-03-01T00:00:00Z",
    ouverte: true,
    close: false,
  },
  modifiable: true,
  club: {
    id: "c1",
    nom: "Club Santé Lycée de Tokoin",
    etablissement: "Lycée de Tokoin",
    prefecture: "Golfe",
    localite: "Lomé",
    dre: "Grand Lomé",
  },
  inscription: null,
  membres,
  encadrants: [
    { encadreur_id: "enc1", nom: "Mensah", prenoms: "Afi", telephone: "+22890000001" },
    { encadreur_id: "enc2", nom: "Adjo", prenoms: "Kossi", telephone: null },
  ],
  ...changements,
});

const ficheDe = (changements: Partial<FicheGenie> = {}): FicheGenie => ({
  id: "i1",
  etat: "brouillon",
  version: 3,
  commune: "Golfe 1",
  chef_nom: "Amegee",
  chef_prenom: "Komi",
  chef_telephone: "+22891000000",
  chef_email: null,
  titulaires: membres.slice(0, 6).map((m) => ({
    ...m,
    contact: null,
    membre: true,
  })),
  remplacants: [],
  encadrants: [
    {
      encadreur_id: "enc1",
      nom: "Mensah",
      prenoms: "Afi",
      telephone: "+22890000001",
      rattache: true,
    },
  ],
  attestee_le: null,
  envoyee_le: null,
  envoyee_par: null,
  decide_le: null,
  motif: null,
  ...changements,
});

beforeEach(() => {
  api.enregistrerGenieClub.mockReset();
  api.envoyerGenieClub.mockReset();
});

describe("FicheInscription", () => {
  it("montre les six places du bloc A et retire un élève choisi des autres listes", () => {
    render(<FicheInscription initiale={vueDe()} />);

    const places = screen.getAllByRole("combobox", { name: /^Titulaire/ });
    expect(places).toHaveLength(6);
    fireEvent.change(places[0]!, { target: { value: "e1" } });

    expect(screen.getByRole("group", { name: /1 \/ 6 titulaires/ })).toBeInTheDocument();
    const options = within(places[1]!)
      .getAllByRole("option")
      .map((o) => o.getAttribute("value"));
    expect(options).not.toContain("e1");
    // Spec 071 : chaque élève par son prénom et son nom, puis sa classe et son pseudonyme.
    expect(
      within(places[1]!).getByRole("option", { name: "Prenom2 Nom2 (2nde, Joueur 2)" }),
    ).toBeInTheDocument();
    // La commune est proposée depuis le référentiel.
    expect(screen.getByLabelText("Commune")).toHaveValue("Lomé");
  });

  it("enregistre la fiche puis l'envoie avec l'attestation", async () => {
    const brouillon = vueDe({ inscription: ficheDe() });
    api.enregistrerGenieClub.mockResolvedValue(brouillon);
    api.envoyerGenieClub.mockResolvedValue(
      vueDe({
        inscription: ficheDe({ etat: "envoyee", version: 4, envoyee_le: "2026-12-07T10:00:00Z" }),
      }),
    );
    render(<FicheInscription initiale={brouillon} />);

    fireEvent.click(screen.getByRole("checkbox", { name: /Je certifie/ }));
    fireEvent.click(screen.getByRole("button", { name: "Envoyer l'inscription" }));

    await waitFor(() => expect(api.envoyerGenieClub).toHaveBeenCalledWith(3, true));
    const entree = api.enregistrerGenieClub.mock.calls[0]![0];
    expect(entree.version).toBe(3);
    expect(entree.titulaires).toHaveLength(6);
    expect(entree.titulaires[0]).toEqual({ eleve_id: "e1", contact: null });
    expect(entree.encadrants).toEqual(["enc1"]);
    expect(await screen.findByRole("status")).toHaveTextContent("Inscription envoyée");
    expect(screen.getByText("Envoyée, en validation")).toBeInTheDocument();
  });

  it("dit l'erreur de l'API sans perdre la saisie", async () => {
    const { ErreurApi } = await import("@/lib/api/client");
    api.enregistrerGenieClub.mockRejectedValue(
      new ErreurApi(422, "Il faut 6 titulaires membres du club."),
    );
    render(<FicheInscription initiale={vueDe()} />);

    fireEvent.change(screen.getByLabelText("Commune"), { target: { value: "Golfe 2" } });
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer le brouillon" }));

    expect(await screen.findByText("Il faut 6 titulaires membres du club.")).toBeInTheDocument();
    expect(screen.getByLabelText("Commune")).toHaveValue("Golfe 2");
  });

  it("signale un élève qui a quitté le club et le motif d'un renvoi", () => {
    const titulaires = ficheDe().titulaires.map((t, i) => (i === 2 ? { ...t, membre: false } : t));
    render(
      <FicheInscription
        initiale={vueDe({
          membres: membres.filter((m) => m.eleve_id !== "e3"),
          inscription: ficheDe({
            etat: "a_corriger",
            titulaires,
            motif: "Le contact du chef manque.",
          }),
        })}
      />,
    );

    expect(screen.getByText(/N'est plus membre du club : remplace-le/)).toBeInTheDocument();
    expect(screen.getByText(/Le contact du chef manque/)).toBeInTheDocument();
    expect(screen.getByText("À corriger")).toBeInTheDocument();
  });

  it("en dehors des inscriptions, la fiche se lit sans se modifier", () => {
    render(
      <FicheInscription
        initiale={vueDe({ modifiable: false, inscription: ficheDe({ etat: "validee" }) })}
      />,
    );

    expect(screen.getByText(/Les inscriptions sont closes/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Envoyer|Enregistrer/ })).not.toBeInTheDocument();
    expect(screen.getAllByRole("combobox", { name: /^Titulaire/ })[0]).toBeDisabled();
  });
});
