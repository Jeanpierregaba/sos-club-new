import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ErreurApi, type CollaborateurDetail } from "@/lib/api/client";

import { LienMotDePasse } from "./LienMotDePasse";

const api = vi.hoisted(() => ({ envoyerLienMotDePasse: vi.fn() }));
const invalidate = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));
vi.mock("@tanstack/react-router", async (original) => ({
  ...(await original<typeof import("@tanstack/react-router")>()),
  useRouter: () => ({ invalidate }),
}));

beforeEach(() => vi.clearAllMocks());

const MOTIF = "Oublié, vu par téléphone.";
const ouvrir = (statut: CollaborateurDetail["statut"] = "actif") => {
  const suivi = { onOuvre: vi.fn(), onEnvoye: vi.fn() };
  render(
    <LienMotDePasse
      collaborateur={{ id: "c-1", email: "ama@exemple.tg", statut }}
      onOuvre={suivi.onOuvre}
      onEnvoye={suivi.onEnvoye}
    />,
  );
  return suivi;
};
const envoyer = async (motif: string) => {
  fireEvent.click(screen.getByRole("button", { name: "Envoyer un lien de mot de passe" }));
  fireEvent.change(screen.getByRole("textbox"), { target: { value: motif } });
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Envoyer le lien" }));
  });
};

describe("LienMotDePasse (spec 055)", () => {
  it.each(["invitation_envoyee", "invitation_expiree", "suspendu", "revoque"] as const)(
    "n'apparaît pas pour un compte « %s »",
    (statut) => {
      ouvrir(statut);
      expect(screen.queryByRole("button")).not.toBeInTheDocument();
    },
  );

  it("envoie le motif, confirme, et efface le message précédent en s'ouvrant", async () => {
    api.envoyerLienMotDePasse.mockResolvedValue({});
    const { onOuvre, onEnvoye } = ouvrir();

    await envoyer(MOTIF);

    expect(onOuvre).toHaveBeenCalledOnce();
    expect(api.envoyerLienMotDePasse).toHaveBeenCalledWith("c-1", MOTIF);
    expect(onEnvoye).toHaveBeenCalledWith("Lien envoyé à ama@exemple.tg, valable 30 minutes.");
    expect(invalidate).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("montre l'échec de l'envoi sans confirmer", async () => {
    const echec = "L'e-mail n'a pas pu partir : rien n'a changé, réessaie dans un moment.";
    api.envoyerLienMotDePasse.mockRejectedValue(new ErreurApi(503, echec));
    const { onEnvoye } = ouvrir();

    await envoyer(MOTIF);

    expect(screen.getByText(echec)).toBeInTheDocument();
    expect(onEnvoye).not.toHaveBeenCalled();
  });

  it("ne se ferme pas pendant l'envoi : son résultat ne doit pas se perdre", async () => {
    let finir = (_: unknown) => {};
    api.envoyerLienMotDePasse.mockReturnValue(new Promise((resolve) => (finir = resolve)));
    ouvrir();

    await envoyer(MOTIF);
    expect(screen.getByRole("button", { name: "Annuler" })).toBeDisabled();
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await act(async () => finir({}));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("rouvre une fenêtre vierge après un échec", async () => {
    const echec = "L'e-mail n'a pas pu partir : rien n'a changé, réessaie dans un moment.";
    api.envoyerLienMotDePasse.mockRejectedValue(new ErreurApi(503, echec));
    ouvrir();
    await envoyer(MOTIF);
    fireEvent.click(screen.getByRole("button", { name: "Annuler" }));

    fireEvent.click(screen.getByRole("button", { name: "Envoyer un lien de mot de passe" }));

    expect(screen.queryByText(echec)).not.toBeInTheDocument();
    expect(screen.getByRole("textbox")).toHaveValue("");
  });

  it("exige un motif", async () => {
    ouvrir();
    await envoyer("ab");
    expect(api.envoyerLienMotDePasse).not.toHaveBeenCalled();
  });
});
