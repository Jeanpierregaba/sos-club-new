import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ErreurApi } from "@/lib/api/client";

import { MotDePasseAdmin } from "./MotDePasseAdmin";

const api = vi.hoisted(() => ({ changerMotDePasse: vi.fn() }));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));

beforeEach(() => vi.clearAllMocks());

async function changer(actuel: string, nouveau: string) {
  fireEvent.click(screen.getByRole("button", { name: "Changer mon mot de passe" }));
  fireEvent.change(screen.getByLabelText("Mot de passe actuel"), { target: { value: actuel } });
  fireEvent.change(screen.getByLabelText(/^Nouveau mot de passe/), { target: { value: nouveau } });
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Changer" }));
  });
}

describe("MotDePasseAdmin (spec 055)", () => {
  it("envoie l'actuel et le nouveau, puis confirme", async () => {
    api.changerMotDePasse.mockResolvedValue(undefined);
    render(<MotDePasseAdmin />);

    await changer("ancien-secret", "nouveau-secret");

    expect(api.changerMotDePasse).toHaveBeenCalledWith("ancien-secret", "nouveau-secret");
    expect(screen.getByText(/Ton mot de passe est changé/)).toBeInTheDocument();
  });

  it("montre le refus de l'API et ne confirme rien", async () => {
    api.changerMotDePasse.mockRejectedValue(
      new ErreurApi(400, "Ton mot de passe actuel est incorrect."),
    );
    render(<MotDePasseAdmin />);

    await changer("faux", "nouveau-secret");

    expect(screen.getByText("Ton mot de passe actuel est incorrect.")).toBeInTheDocument();
    expect(screen.queryByText(/Ton mot de passe est changé/)).not.toBeInTheDocument();
  });
});
