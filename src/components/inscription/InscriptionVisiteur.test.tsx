import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { InscriptionVisiteur } from "./InscriptionVisiteur";

// Le mot de passe et sa confirmation (la confirmation reste sur le site) : le visiteur est le formulaire le plus court.
const inscrireVisiteur = vi.hoisted(() => vi.fn());

vi.mock("@tanstack/react-router", () => ({ useRouter: () => ({ navigate: vi.fn() }) }));
vi.mock("@tanstack/react-query", () => ({ useQueryClient: () => ({ setQueryData: vi.fn() }) }));
vi.mock("@/lib/activite", () => ({ useEtapesInscription: () => () => {} }));
vi.mock("@/components/inscription/commun", async (original) => ({
  ...(await original<typeof import("@/components/inscription/commun")>()),
  LienCharte: () => <span>charte</span>,
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  inscrireVisiteur,
}));

const { ErreurApi } = await import("@/lib/api/client");

// jsdom ne fait pas défiler la page : le formulaire remonte au message d'erreur.
Element.prototype.scrollIntoView = vi.fn();

function champ(nom: string): HTMLInputElement {
  const element = document.querySelector<HTMLInputElement>(`[name="${nom}"]`);
  if (!element) throw new Error(`champ ${nom} introuvable`);
  return element;
}

function remplir(motDePasse: string, confirmation: string) {
  const valeurs: Record<string, string> = {
    nom: "Essai",
    prenom: "Ama",
    telephone: "90 00 00 21",
    ville: "Lomé",
    email: "ama@example.org",
    motDePasse,
    confirmation,
  };
  for (const [nom, valeur] of Object.entries(valeurs)) {
    fireEvent.change(champ(nom), { target: { value: valeur } });
  }
  for (const caseACocher of screen.getAllByRole("checkbox")) fireEvent.click(caseACocher);
}

const envoyer = () => fireEvent.click(screen.getByRole("button", { name: "Recevoir mon code" }));

describe("InscriptionVisiteur : confirmation du mot de passe", () => {
  beforeEach(() => inscrireVisiteur.mockReset());

  it("laisse les deux champs tels quels quand ils sont affichés en clair", () => {
    render(<InscriptionVisiteur />);
    fireEvent.click(screen.getByRole("button", { name: "Afficher le mot de passe" }));

    for (const nom of ["motDePasse", "confirmation"]) {
      expect(champ(nom)).toHaveAttribute("type", "text");
      expect(champ(nom)).toHaveAttribute("autocapitalize", "none");
      expect(champ(nom)).toHaveAttribute("autocorrect", "off");
      expect(champ(nom)).toHaveAttribute("spellcheck", "false");
    }
  });

  it("bloque l'envoi quand les deux mots de passe diffèrent", async () => {
    render(<InscriptionVisiteur />);
    remplir("monchat12", "Monchat12");
    envoyer();

    expect(
      await screen.findByText("Les deux mots de passe ne sont pas identiques."),
    ).toBeInTheDocument();
    expect(inscrireVisiteur).not.toHaveBeenCalled();
  });

  it("n'envoie pas la confirmation à l'API, et vide les deux champs après un refus", async () => {
    inscrireVisiteur.mockRejectedValueOnce(new ErreurApi(422, "Un de ces éléments est déjà pris."));
    render(<InscriptionVisiteur />);
    remplir("monchat12", "monchat12");
    envoyer();

    await waitFor(() => expect(inscrireVisiteur).toHaveBeenCalledTimes(1));
    const corps = inscrireVisiteur.mock.calls[0]?.[0];
    expect(corps).toMatchObject({ mot_de_passe: "monchat12" });
    expect(corps).not.toHaveProperty("confirmation");
    await waitFor(() => expect(champ("motDePasse")).toHaveValue(""));
    expect(champ("confirmation")).toHaveValue("");
  });
});
