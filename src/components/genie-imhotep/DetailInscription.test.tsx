import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DetailInscription } from "./DetailInscription";
import type { InscriptionGenieAdmin } from "@/lib/api/client";

const api = vi.hoisted(() => ({
  validerInscriptionGenie: vi.fn(),
  renvoyerInscriptionGenie: vi.fn(),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const participant = (i: number, membre = true) => ({
  eleve_id: `e${i}`,
  nom: `Nom${i}`,
  prenoms: `Prenom${i}`,
  classe: "1re",
  pseudonyme: `Joueur ${i}`,
  contact: i === 1 ? "+22890000010" : null,
  membre,
});

const ficheDe = (changements: Partial<InscriptionGenieAdmin> = {}): InscriptionGenieAdmin => ({
  id: "i1",
  etat: "envoyee",
  version: 5,
  commune: "Golfe 1",
  chef_nom: "Amegee",
  chef_prenom: "Komi",
  chef_telephone: "+22891000000",
  chef_email: "direction@example.org",
  titulaires: [1, 2, 3, 4, 5, 6].map((i) => participant(i)),
  remplacants: [participant(7, false)],
  encadrants: [
    { encadreur_id: "enc1", nom: "Mensah", prenoms: "Afi", telephone: null, rattache: true },
  ],
  attestee_le: "2026-12-07T10:00:00Z",
  envoyee_le: "2026-12-07T10:00:00Z",
  envoyee_par: "enc1",
  decide_le: null,
  motif: null,
  edition_id: "ed2",
  club: {
    id: "c1",
    nom: "Club Santé Lycée de Tokoin",
    etablissement: "Lycée de Tokoin",
    prefecture: "Golfe",
    localite: "Lomé",
    dre: "Grand Lomé",
  },
  signalements: 1,
  ...changements,
});

beforeEach(() => {
  api.validerInscriptionGenie.mockReset();
  api.renvoyerInscriptionGenie.mockReset();
});

describe("DetailInscription", () => {
  it("montre la fiche entière et signale qui n'est plus membre", () => {
    render(
      <DetailInscription inscription={ficheDe()} decideur close={false} onDecision={vi.fn()} />,
    );

    expect(screen.getByText("Bloc principal (A) — 6 / 6")).toBeInTheDocument();
    expect(screen.getByText("+22890000010")).toBeInTheDocument();
    expect(screen.getByText(/direction@example.org/)).toBeInTheDocument();
    expect(screen.getByText("n'est plus membre")).toBeInTheDocument();
    expect(screen.getByText(/Une personne de la fiche n'est plus membre/)).toBeInTheDocument();
  });

  it("valide une fiche envoyée avec sa version", async () => {
    const apres = ficheDe({ etat: "validee", version: 6 });
    api.validerInscriptionGenie.mockResolvedValue(apres);
    const onDecision = vi.fn();
    render(
      <DetailInscription inscription={ficheDe()} decideur close={false} onDecision={onDecision} />,
    );

    fireEvent.click(screen.getByRole("button", { name: /Valider l'inscription/ }));
    fireEvent.click(screen.getByRole("button", { name: "Valider" }));

    await waitFor(() => expect(onDecision).toHaveBeenCalledWith(apres));
    expect(api.validerInscriptionGenie).toHaveBeenCalledWith("i1", 5);
  });

  it("renvoie une fiche au club seulement avec un motif", async () => {
    api.renvoyerInscriptionGenie.mockResolvedValue(ficheDe({ etat: "a_corriger" }));
    render(
      <DetailInscription
        inscription={ficheDe({ etat: "validee" })}
        decideur
        close={false}
        onDecision={vi.fn()}
      />,
    );

    expect(screen.queryByRole("button", { name: /Valider l'inscription/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Renvoyer au club/ }));
    fireEvent.click(screen.getByRole("button", { name: "Renvoyer au club" }));
    expect(await screen.findByText(/au moins 5 caractères/)).toBeInTheDocument();
    expect(api.renvoyerInscriptionGenie).not.toHaveBeenCalled();

    fireEvent.change(screen.getByRole("textbox"), {
      target: { value: "La classe d'un titulaire est fausse." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Renvoyer au club" }));
    await waitFor(() =>
      expect(api.renvoyerInscriptionGenie).toHaveBeenCalledWith(
        "i1",
        5,
        "La classe d'un titulaire est fausse.",
      ),
    );
  });

  it("sans le droit d'approuver, ou édition close, aucune décision", () => {
    const { rerender } = render(
      <DetailInscription
        inscription={ficheDe()}
        decideur={false}
        close={false}
        onDecision={vi.fn()}
      />,
    );
    expect(screen.queryByRole("button")).not.toBeInTheDocument();

    rerender(<DetailInscription inscription={ficheDe()} decideur close onDecision={vi.fn()} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
