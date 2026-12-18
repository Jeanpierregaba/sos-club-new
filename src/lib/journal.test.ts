import { describe, expect, it } from "vitest";

import type { OperationJournal } from "@/lib/api/client";
import {
  actionsDeCategorie,
  comparaison,
  libelleConcerne,
  lienCible,
  lienPersonne,
  lireRecherche,
  parametresApi,
} from "@/lib/journal";

const ID = "0b7c6a52-6f1e-4c8a-9d3b-2a1e5f4c3d21";

const operation = (champs: Partial<OperationJournal>): OperationJournal => ({
  id: ID,
  quand: "2026-12-18T10:00:00Z",
  auteur_id: null,
  auteur_libelle: null,
  action: "connexion",
  cible_type: null,
  cible_id: null,
  perimetre: null,
  details: {},
  auteur_profil: null,
  cible_libelle: null,
  concerne: null,
  club: null,
  etablissement: null,
  iesg: null,
  dre: null,
  ...champs,
});

describe("lireRecherche", () => {
  it("garde les filtres valides", () => {
    expect(
      lireRecherche({
        q: "Kofi",
        categorie: "clubs",
        action: "adhesion_validee",
        profil_auteur: "aucun",
        profil_concerne: "eleve",
        dre: "MAR",
        iesg: ID,
        etablissement: ID,
        depuis: "2026-12-01",
        avant: "2026-12-18",
        page: "3",
        entree: ID,
      }),
    ).toEqual({
      q: "Kofi",
      categorie: "clubs",
      action: "adhesion_validee",
      profil_auteur: "aucun",
      profil_concerne: "eleve",
      dre: "MAR",
      iesg: ID,
      etablissement: ID,
      depuis: "2026-12-01",
      avant: "2026-12-18",
      page: 3,
      entree: ID,
    });
  });

  it("ignore une adresse modifiée à la main", () => {
    expect(
      lireRecherche({
        categorie: "inconnue",
        action: "pas_une_action",
        profil_auteur: "pirate",
        profil_concerne: "aucun",
        iesg: "1",
        etablissement: "<script>",
        depuis: "hier",
        page: "-2",
        entree: "x",
        q: "   ",
        etablissement_nom: "Faux nom",
        cible_id: ID,
      }),
    ).toEqual({});
    // Une recherche d'un caractère, que l'API refuserait, n'affiche pas une page en erreur.
    expect(lireRecherche({ q: "a" })).toEqual({});
    expect(lireRecherche({ q: " ab " })).toEqual({ q: " ab " });
  });
});

describe("parametresApi", () => {
  it("envoie les actions de la catégorie, et les jours en heures UTC", () => {
    const p = parametresApi({ categorie: "genie", depuis: "2026-12-01", avant: "2026-12-02" });
    expect(p.action).toEqual(actionsDeCategorie("genie"));
    expect(p.action).toContain("genie_edition_creee");
    expect(p.depuis).toBe("2026-12-01T00:00:00Z");
    expect(p.avant).toBe("2026-12-02T23:59:59Z");
  });

  it("une action choisie l'emporte sur sa catégorie", () => {
    expect(parametresApi({ categorie: "clubs", action: "adhesion_validee" }).action).toBe(
      "adhesion_validee",
    );
  });

  it("n'envoie pas la fiche ouverte", () => {
    const p = parametresApi({ entree: ID, etablissement: ID });
    expect(p).not.toHaveProperty("entree");
    expect(p.etablissement).toBe(ID);
  });
});

describe("personne et cible", () => {
  const personne = {
    id: ID,
    profil: "eleve" as const,
    libelle: "Ama Mensah (ama)",
    identifiant: "ama",
    pseudonyme: "Ama du Golfe",
    efface: false,
  };

  it("un compte effacé ne se montre pas et n'a pas de lien", () => {
    const e = operation({
      cible_type: "utilisateur",
      cible_id: ID,
      concerne: { ...personne, libelle: null, identifiant: null, pseudonyme: null, efface: true },
    });
    expect(libelleConcerne(e)).toBe("Compte effacé");
    expect(lienPersonne(e)).toBeNull();
  });

  it("une personne a sa fiche d'inscrit, un forum sa page", () => {
    expect(lienPersonne(operation({ concerne: personne }))).toEqual({
      to: "/admin/inscrits/$id",
      params: { id: ID },
    });
    expect(lienPersonne(operation({ concerne: { ...personne, profil: "admin" } }))).toBeNull();
    expect(lienCible(operation({ cible_type: "forum", cible_id: ID }))?.to).toBe(
      "/admin/forums/$id",
    );
    expect(lienCible(operation({ cible_type: "semestre", cible_id: ID }))).toBeNull();
  });

  it("sans personne, le nom de l'objet visé", () => {
    expect(libelleConcerne(operation({ cible_type: "club", cible_libelle: "Club Lumière" }))).toBe(
      "Club Lumière",
    );
    expect(libelleConcerne(operation({}))).toBeNull();
    // Un objet nommé qui n'existe plus, et un réglage, qui n'a pas de nom.
    expect(libelleConcerne(operation({ cible_type: "contenu", cible_id: ID }))).toBe("Introuvable");
    expect(
      libelleConcerne(operation({ cible_type: "etat_site", cible_id: "maintenance" })),
    ).toBeNull();
  });
});

describe("comparaison", () => {
  it("met avant et après côte à côte, champ par champ", () => {
    expect(comparaison({ avant: { nom: "A" }, apres: { nom: "B", ville: "Lomé" } })).toEqual([
      { champ: "nom", avant: "A", apres: "B" },
      { champ: "ville", avant: undefined, apres: "Lomé" },
    ]);
    expect(comparaison({ motif: "doublon" })).toBeNull();
  });
});
