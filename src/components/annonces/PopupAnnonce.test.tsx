import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AnnoncePublique } from "@/lib/api/client";
import { overwriteGetLocale } from "@/paraglide/runtime.js";

import { PopupAnnonce } from "./PopupAnnonce";

const etat = { location: { pathname: "/" } };
const pousser = vi.fn();
vi.mock("@tanstack/react-router", async (original) => ({
  ...(await original<typeof import("@tanstack/react-router")>()),
  useRouterState: ({ select }: { select: (e: typeof etat) => unknown }) => select(etat),
  useRouter: () => ({ history: { push: pousser } }),
}));

const charger = vi.fn<() => Promise<AnnoncePublique | null>>();
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  chargerAnnonceEnCours: () => charger(),
}));

// jsdom ne télécharge ni ne décode d'image : l'API répond 404 pour une adresse « cassee », sinon des octets, et
// l'image se décode aussitôt.
class ImageImmediate {
  onload: (() => void) | null = null;
  set src(_adresse: string) {
    queueMicrotask(() => this.onload?.());
  }
}
const telecharger = vi.fn(async (adresse: string) =>
  adresse.includes("cassee")
    ? new Response(null, { status: 404 })
    : new Response(new Blob(["RIFF"], { type: "image/webp" })),
);

const annonce = (champs: Partial<AnnoncePublique> = {}): AnnoncePublique => ({
  id: "01a254f1-4fce-7106-b849-829e142619be",
  version: 1,
  image: "/api/annonces/01a254f1-4fce-7106-b849-829e142619be/image/grande?v=1",
  texte_alternatif: "Finale nationale Génie Imhotep, samedi 14 mars à Lomé",
  lien: "/agenda",
  ...champs,
});

const popup = () => screen.findByRole("dialog", {}, { timeout: 2000 });

beforeEach(() => {
  vi.stubGlobal("Image", ImageImmediate);
  vi.stubGlobal("fetch", telecharger);
  URL.createObjectURL = vi.fn(() => "blob:annonce");
  URL.revokeObjectURL = vi.fn();
  charger.mockResolvedValue(annonce());
});

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
  etat.location.pathname = "/";
  overwriteGetLocale(() => "fr");
  pousser.mockReset();
  charger.mockReset();
  telecharger.mockClear();
});

describe("popup d'annonce (spec 069)", () => {
  it("s'ouvre avec l'image et son texte alternatif, puis ne revient pas dans la même visite", async () => {
    const { unmount } = render(<PopupAnnonce />);
    const fenetre = await popup();
    expect(fenetre).toHaveAccessibleName("Annonce");
    // Téléchargée une seule fois, puis affichée depuis la mémoire.
    expect(screen.getByRole("img", { name: annonce().texte_alternatif })).toHaveAttribute(
      "src",
      "blob:annonce",
    );
    expect(telecharger).toHaveBeenCalledTimes(1);
    expect(telecharger).toHaveBeenCalledWith(annonce().image);
    fireEvent.click(screen.getByRole("button", { name: "Fermer" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    unmount();

    // Nouveau chargement complet de la page, même onglet.
    render(<PopupAnnonce />);
    await waitFor(() => expect(charger).toHaveBeenCalledTimes(2));
    await new Promise((r) => setTimeout(r, 1000));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("se ferme à la touche Échap et d'un clic hors de l'image, et s'en souvient", async () => {
    const { unmount } = render(<PopupAnnonce />);
    fireEvent.keyDown(await popup(), { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(window.sessionStorage.getItem("annonce-vue")).toBe(`${annonce().id}:1`);
    unmount();

    window.sessionStorage.clear();
    render(<PopupAnnonce />);
    const fenetre = await popup();
    fireEvent.click(fenetre);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(window.sessionStorage.getItem("annonce-vue")).toBe(`${annonce().id}:1`);
  });

  it("revient si l'annonce a changé de version", async () => {
    window.sessionStorage.setItem("annonce-vue", `${annonce().id}:1`);
    charger.mockResolvedValue(annonce({ version: 2 }));
    render(<PopupAnnonce />);
    expect(await popup()).toBeInTheDocument();
  });

  it("n'est jamais demandé dans l'admin ni sur la connexion, même en anglais", async () => {
    for (const chemin of ["/admin/annonces", "/en/connexion"]) {
      etat.location.pathname = chemin;
      const { unmount } = render(<PopupAnnonce />);
      await new Promise((r) => setTimeout(r, 50));
      unmount();
    }
    expect(charger).not.toHaveBeenCalled();
  });

  it("un lien interne garde la langue et navigue dans le site", async () => {
    overwriteGetLocale(() => "en");
    etat.location.pathname = "/en";
    render(<PopupAnnonce />);
    await popup();
    const plus = screen.getByRole("link", { name: /Learn more/ });
    expect(plus).toHaveAttribute("href", "/en/agenda");
    expect(plus).not.toHaveAttribute("target");
    fireEvent.click(plus);
    expect(pousser).toHaveBeenCalledWith("/en/agenda");
    expect(window.sessionStorage.getItem("annonce-vue")).toBe(`${annonce().id}:1`);
  });

  it("un Ctrl-clic sur un lien interne laisse le navigateur ouvrir un onglet", async () => {
    render(<PopupAnnonce />);
    await popup();
    const plus = screen.getByRole("link", { name: "En savoir plus" });
    // Le site n'a rien empêché ; on retient la navigation, que jsdom ne sait pas faire.
    let empechee: boolean | undefined;
    const retenir = (e: Event) => {
      empechee = e.defaultPrevented;
      e.preventDefault();
    };
    window.addEventListener("click", retenir);
    fireEvent.click(plus, { ctrlKey: true });
    window.removeEventListener("click", retenir);
    expect(empechee).toBe(false);
    expect(pousser).not.toHaveBeenCalled();
  });

  it("un lien externe s'ouvre dans un nouvel onglet, sans accès à la page", async () => {
    charger.mockResolvedValue(annonce({ lien: "https://exemple.tg/finale" }));
    render(<PopupAnnonce />);
    await popup();
    // Le nouvel onglet est annoncé aux lecteurs d'écran.
    const plus = screen.getByRole("link", {
      name: "En savoir plus (s'ouvre dans un nouvel onglet)",
    });
    expect(plus).toHaveAttribute("href", "https://exemple.tg/finale");
    expect(plus).toHaveAttribute("target", "_blank");
    expect(plus).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("sans lien, seul le bouton de fermeture apparaît", async () => {
    charger.mockResolvedValue(annonce({ lien: null }));
    render(<PopupAnnonce />);
    await popup();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("une erreur de l'API ou une image cassée n'affiche rien", async () => {
    charger.mockRejectedValueOnce(new Error("hors ligne"));
    const { unmount } = render(<PopupAnnonce />);
    await new Promise((r) => setTimeout(r, 1000));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    unmount();

    charger.mockResolvedValue(annonce({ image: "/cassee.webp" }));
    render(<PopupAnnonce />);
    await new Promise((r) => setTimeout(r, 1000));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
