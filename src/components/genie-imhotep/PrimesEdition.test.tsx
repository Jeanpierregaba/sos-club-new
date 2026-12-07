import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PrimesEdition } from "./PrimesEdition";
import type { PrimesGenieAdmin } from "@/lib/api/client";

const api = vi.hoisted(() => ({ primerJoueurGenie: vi.fn(), retirerPrimeGenie: vi.fn() }));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

const candidat = {
  eleve_id: "e1",
  nom: "Afi Mensah",
  pseudonyme: "AfiQuiz",
  club: "Club Santé Tokoin",
};
const primes = (avec = false): PrimesGenieAdmin => ({
  primes: avec ? [{ ...candidat, id: "p1", distinction: "Meilleur joueur", rang: 1 }] : [],
  candidats: [candidat],
});

beforeEach(() => Object.values(api).forEach((f) => f.mockReset()));

describe("PrimesEdition", () => {
  it("prime un joueur inscrit", async () => {
    api.primerJoueurGenie.mockResolvedValue({});
    const onChange = vi.fn();
    render(
      <PrimesEdition
        editionId="ed2"
        primes={primes()}
        organisateur
        close={false}
        onChange={onChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Primer un joueur/ }));
    fireEvent.change(screen.getByLabelText("Joueur"), { target: { value: "e1" } });
    fireEvent.change(screen.getByLabelText("Distinction"), {
      target: { value: " Meilleur joueur de la finale " },
    });
    fireEvent.click(screen.getByRole("button", { name: "Primer" }));

    await waitFor(() => expect(onChange).toHaveBeenCalled());
    expect(api.primerJoueurGenie).toHaveBeenCalledWith("ed2", {
      eleve_id: "e1",
      distinction: "Meilleur joueur de la finale",
      rang: 1,
    });
  });

  it("retire une distinction", async () => {
    api.retirerPrimeGenie.mockResolvedValue(undefined);
    render(
      <PrimesEdition
        editionId="ed2"
        primes={primes(true)}
        organisateur
        close={false}
        onChange={vi.fn()}
      />,
    );
    expect(screen.getByText("AfiQuiz (Afi Mensah) · Club Santé Tokoin")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retirer" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Retirer" }));
    await waitFor(() => expect(api.retirerPrimeGenie).toHaveBeenCalledWith("p1"));
  });

  it("une DRE ou une édition close ne prime personne", () => {
    const { rerender } = render(
      <PrimesEdition
        editionId="ed2"
        primes={primes(true)}
        organisateur={false}
        close={false}
        onChange={vi.fn()}
      />,
    );
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    rerender(
      <PrimesEdition editionId="ed2" primes={primes(true)} organisateur close onChange={vi.fn()} />,
    );
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
