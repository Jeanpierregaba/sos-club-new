import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EtablissementDemande } from "./EtablissementDemande";
import type { DemandeEncadreur } from "@/lib/api/client";

const tokoin: DemandeEncadreur["etablissement"] = {
  id: "etab-1",
  nom: "Lycée de Tokoin I",
  statut: "actif",
  iesg: "IESG Golfe",
  dre_code: "grand-lome",
  dre: "Grand Lomé",
};
const kara = {
  ...tokoin,
  id: "etab-2",
  nom: "Lycée de Kara",
  iesg: "IESG Kozah",
  dre_code: "kara",
  dre: "Kara",
};

const afficher = (
  etablissement: DemandeEncadreur["etablissement"],
  etablissement_precedent: DemandeEncadreur["etablissement_precedent"],
) =>
  render(
    <EtablissementDemande
      demande={{ etablissement, etablissement_precedent, commune: null } as DemandeEncadreur}
    />,
  );

describe("EtablissementDemande", () => {
  it("montre l'ancien et le nouvel établissement d'un changement", () => {
    const { container } = afficher(kara, tokoin);

    expect(container).toHaveTextContent("Ancien : Lycée de Tokoin I");
    expect(container).toHaveTextContent("IESG Golfe · Grand Lomé");
    expect(container).toHaveTextContent("Nouveau : Lycée de Kara");
  });

  it("signale un retour à l'établissement déjà validé", () => {
    const { container } = afficher(tokoin, tokoin);

    expect(screen.getByText("Retour à son établissement")).toBeInTheDocument();
    expect(container).not.toHaveTextContent(/Ancien|Nouveau/);
  });

  it("ne parle pas de changement pour une inscription", () => {
    const { container } = afficher(tokoin, null);

    expect(container).toHaveTextContent("Lycée de Tokoin I");
    expect(container).not.toHaveTextContent(/Ancien|Nouveau|Retour/);
  });
});
