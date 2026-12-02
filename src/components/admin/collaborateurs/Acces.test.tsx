import { act, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  ErreurApi,
  type Catalogue,
  type CollaborateurDetail,
  type RoleDetail,
} from "@/lib/api/client";
import { libelleRole } from "@/lib/admin";

import { DialogueCode } from "./DialogueCode";
import { FormulaireRole } from "./FormulaireRole";
import { OngletCompte } from "./OngletCompte";
import { OngletRole } from "./OngletRole";
import { OngletSecurite } from "./OngletSecurite";

const api = vi.hoisted(() => ({
  apercevoirRole: vi.fn(),
  modifierRole: vi.fn(),
  creerRole: vi.fn(),
  modifierDroits: vi.fn(),
  modifierCompte: vi.fn(),
}));
const router = vi.hoisted(() => ({ invalidate: vi.fn(), navigate: vi.fn() }));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  ...api,
}));
vi.mock("@tanstack/react-router", async (original) => ({
  ...(await original<typeof import("@tanstack/react-router")>()),
  useRouter: () => router,
  Link: ({ children }: { children: ReactNode }) => <a href="/x">{children}</a>,
}));

beforeEach(() => vi.clearAllMocks());

const droit = (module: string) => ({ module, action: "consulter" as const });
const catalogue = {
  modules: [
    { id: "journal", libelle: "Journal", disponible: true, actions: ["consulter"] },
    {
      id: "quiz",
      libelle: "Quiz",
      disponible: true,
      actions: ["consulter"],
      note: "L'export des candidats demande « Inscrits : exporter ».",
    },
    { id: "cartes", libelle: "Cartes", disponible: false, actions: ["consulter"] },
  ],
  actions: { consulter: "Consulter" },
  sensibles: [],
  reserves: [{ id: "roles", libelle: "Rôles", detail: "Créer, modifier, dupliquer, désactiver." }],
  roles: [
    { id: "r-1", libelle: "Veille", actif: true, version: 7, droits: [droit("journal")] },
    { id: "r-2", libelle: "Ancien", actif: false, droits: [droit("quiz")] },
  ],
  dre: {},
  dre_actives: [],
} as unknown as Catalogue;

const personne = (champs: Partial<CollaborateurDetail> = {}) =>
  ({
    id: "c-1",
    email: "ama@exemple.tg",
    prenom: "Ama",
    nom: "Kodom",
    identifiant: "ama",
    role_id: "r-1",
    sur_mesure: false,
    version: 4,
    perimetre_dre: null,
    super_admin: false,
    statut: "actif",
    fin_acces: null,
    double_auth_active: true,
    double_auth_protegee_jusqu_au: null,
    email_en_attente: null,
    droits: [droit("journal")],
    ...champs,
  }) as CollaborateurDetail;

const agir = vi.fn(async (f: () => Promise<unknown>) => {
  await f();
  return true;
});

const ecrire = (nom: RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(nom), { target: { value } });
const cliquer = (nom: string | RegExp) =>
  act(async () => {
    fireEvent.click(screen.getByRole("button", { name: nom }));
  });

describe("le rôle affiché", () => {
  it.each([
    [{ super_admin: true, role_id: null, sur_mesure: true }, "Super-administrateur"],
    [{ super_admin: false, role_id: "r-1", sur_mesure: false }, "Veille"],
    [{ super_admin: false, role_id: "r-1", sur_mesure: true }, "Sur mesure (origine : Veille)"],
    [{ super_admin: false, role_id: null, sur_mesure: true }, "Sur mesure"],
  ])("%o", (c, attendu) => expect(libelleRole(c, catalogue.roles)).toBe(attendu));
});

describe("OngletRole", () => {
  const ouvrir = (champs: Partial<CollaborateurDetail> = {}, moiMeme = false) =>
    render(
      <OngletRole
        c={personne(champs)}
        catalogue={catalogue}
        moiMeme={moiMeme}
        agir={agir}
        enCours={false}
      />,
    );

  it("passe sur mesure dès qu'une case change, et se réaligne", async () => {
    ouvrir();
    expect(screen.getByRole("status")).toHaveTextContent("Suit le rôle « Veille »");
    fireEvent.click(screen.getByLabelText("Quiz : Consulter"));
    expect(screen.getByRole("status")).toHaveTextContent("Sur mesure");
    expect(screen.getByRole("status")).toHaveTextContent("En plus : Quiz : consulter");
    await cliquer("Réaligner sur le rôle");
    expect(screen.getByRole("status")).toHaveTextContent("Suit le rôle");
  });

  it("enregistre le rôle, la grille, la version et le motif", async () => {
    ouvrir();
    fireEvent.click(screen.getByLabelText("Quiz : Consulter"));
    const bouton = screen.getByRole("button", { name: "Enregistrer" });
    expect(bouton).toBeDisabled();
    ecrire(/^Motif/, "Renfort");
    await cliquer("Enregistrer");
    expect(api.modifierDroits).toHaveBeenCalledWith("c-1", {
      version: 4,
      role_id: "r-1",
      role_version: 7,
      droits: [droit("journal"), droit("quiz")],
      perimetre_dre: null,
      fin_acces: null,
      motif: "Renfort",
    });
  });

  it("ne propose pas un rôle désactivé, sauf à qui l'a déjà", () => {
    const { unmount } = ouvrir();
    expect(screen.queryByRole("option", { name: /Ancien/ })).toBeNull();
    unmount();
    ouvrir({ role_id: "r-2" });
    expect(screen.getByRole("option", { name: "Ancien (désactivé)" })).toBeInTheDocument();
  });

  it.each([
    ["son propre compte", {}, true],
    ["un compte révoqué", { statut: "revoque" as const }, false],
  ])("est en lecture seule pour %s", (_, champs, moiMeme) => {
    ouvrir(champs, moiMeme);
    expect(screen.queryByRole("button", { name: "Enregistrer" })).toBeNull();
    expect(screen.getByLabelText("Journal : Consulter")).toBeDisabled();
  });

  it("replie les modules à venir", async () => {
    ouvrir();
    expect(screen.queryByLabelText("Cartes : Consulter")).toBeNull();
    await cliquer(/Afficher les modules à venir/);
    expect(screen.getByLabelText("Cartes : Consulter")).toBeInTheDocument();
  });
});

describe("OngletCompte", () => {
  const ouvrir = (champs: Partial<CollaborateurDetail> = {}) =>
    render(
      <OngletCompte
        c={personne(champs)}
        agir={agir}
        enCours={false}
        onSucces={vi.fn()}
        lien={null}
        onLien={vi.fn()}
      />,
    );

  it("enregistre l'identité et prévient du nouvel identifiant", async () => {
    ouvrir();
    ecrire(/^Identifiant/, "ama.k");
    expect(screen.getByText(/prévenue par e-mail/)).toBeInTheDocument();
    ecrire(/^Motif/, "Faute de frappe");
    await cliquer("Enregistrer");
    expect(api.modifierCompte).toHaveBeenCalledWith("c-1", {
      version: 4,
      prenom: "Ama",
      nom: "Kodom",
      identifiant: "ama.k",
      motif: "Faute de frappe",
    });
  });

  it("ne demande pas d'identifiant à un invité", () => {
    ouvrir({ identifiant: null, statut: "invitation_envoyee" });
    expect(screen.getByLabelText(/^Identifiant/)).toBeDisabled();
  });

  it("montre l'adresse en attente", () => {
    ouvrir({ email_en_attente: { email: "neuf@exemple.tg", expire_le: "2026-12-02T10:00:00Z" } });
    expect(screen.getByText(/neuf@exemple.tg attend sa confirmation/)).toBeInTheDocument();
  });
});

describe("OngletSecurite", () => {
  const ouvrir = (champs: Partial<CollaborateurDetail> = {}, moiMeme = false) =>
    render(
      <OngletSecurite
        c={personne(champs)}
        catalogue={catalogue}
        moiMeme={moiMeme}
        agir={agir}
        enCours={false}
        onMessage={vi.fn()}
      />,
    );

  it("dit ce qui manque pour nommer un super-administrateur", () => {
    ouvrir({ double_auth_active: false, perimetre_dre: "kara" });
    expect(screen.getByRole("button", { name: /Nommer/ })).toBeDisabled();
    expect(screen.getByText(/un périmètre national, sa double authent/)).toBeInTheDocument();
  });

  it("protège la double authentification après un changement d'adresse", () => {
    ouvrir({ double_auth_protegee_jusqu_au: "2026-12-02T10:00:00Z" });
    expect(screen.getByRole("button", { name: /Réinitialiser la 2FA/ })).toBeDisabled();
  });

  it("n'offre rien sur son propre compte", () => {
    ouvrir({}, true);
    expect(screen.queryByRole("button")).toBeNull();
  });
});

describe("DialogueCode", () => {
  it("exige un motif et un code, et affiche le refus de l'API", async () => {
    const onConfirme = vi.fn().mockRejectedValue(new ErreurApi(422, "Code incorrect."));
    render(
      <DialogueCode
        titre="T"
        description="D"
        bouton="Nommer"
        onFerme={vi.fn()}
        onConfirme={onConfirme}
      />,
    );
    expect(screen.getByRole("button", { name: "Nommer" })).toBeDisabled();
    ecrire(/^Motif/, "Relève");
    ecrire(/^Ton code/, "123456");
    await cliquer("Nommer");
    expect(onConfirme).toHaveBeenCalledWith("Relève", "123456");
    expect(screen.getByRole("alert")).toHaveTextContent("Code incorrect.");
  });
});

describe("FormulaireRole", () => {
  const role = {
    id: "r-1",
    nom: "Veille",
    description: null,
    actif: true,
    version: 3,
    droits: [droit("journal")],
    sur_mesure: [{ id: "c-9", nom: "Yao Mensah", double_auth_a_activer: false }],
  } as unknown as RoleDetail;

  it("montre l'aperçu avant d'enregistrer, puis envoie les personnes montrées", async () => {
    api.apercevoirRole.mockResolvedValue({
      version: 3,
      ajoutes: [droit("quiz")],
      retires: [],
      touches: [
        { id: "c-1", nom: "Ama Kodom", double_auth_a_activer: true },
        { id: "c-2", nom: "Kofi Agbo", double_auth_a_activer: false },
      ],
    });
    render(<FormulaireRole role={role} modele={null} catalogue={catalogue} />);
    expect(screen.getByText("Yao Mensah")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Quiz : Consulter"));
    await cliquer("Vérifier et enregistrer");
    expect(screen.getByText(/Change tout de suite pour : Ama Kodom, Kofi Agbo/)).toBeVisible();
    expect(screen.getByText(/Devront activer la double authentification/)).toHaveTextContent(
      /: Ama Kodom\.$/,
    );
    expect(api.modifierRole).not.toHaveBeenCalled();
    ecrire(/^Motif/, "Renfort");
    await cliquer("Enregistrer");
    expect(api.modifierRole).toHaveBeenCalledWith("r-1", {
      nom: "Veille",
      description: null,
      droits: [droit("journal"), droit("quiz")],
      motif: "Renfort",
      version: 3,
      suiveurs: ["c-1", "c-2"],
    });
  });

  it("duplique un rôle sous un autre nom", async () => {
    render(<FormulaireRole role={null} modele={role} catalogue={catalogue} />);
    expect(screen.getByLabelText("Nom du rôle")).toHaveValue("Veille (copie)");
    await cliquer("Créer le rôle");
    ecrire(/^Motif/, "Variante");
    await cliquer("Créer");
    expect(api.creerRole).toHaveBeenCalledWith({
      nom: "Veille (copie)",
      description: null,
      droits: [droit("journal")],
      motif: "Variante",
    });
  });

  it("ne crée pas un rôle sans droit", () => {
    render(<FormulaireRole role={null} modele={null} catalogue={catalogue} />);
    ecrire(/^Nom du rôle/, "Vide");
    expect(screen.getByRole("button", { name: "Créer le rôle" })).toBeDisabled();
  });
});

describe("MatriceDroits (spec 060)", () => {
  it("dit les droits empruntés et montre ce qui reste réservé, sans case à cocher", () => {
    render(<FormulaireRole role={null} modele={null} catalogue={catalogue} />);

    expect(
      screen.getByText("L'export des candidats demande « Inscrits : exporter »."),
    ).toBeTruthy();
    const reserve = screen.getByRole("region", { name: /Réservé au super-administrateur/ });
    expect(reserve.textContent).toContain("Rôles");
    expect(reserve.querySelector("input")).toBeNull();
  });
});
