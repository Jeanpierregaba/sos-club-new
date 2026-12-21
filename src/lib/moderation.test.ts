import { describe, expect, it } from "vitest";

import {
  actionsRetire,
  changerDOnglet,
  lireRecherche,
  parametresApi,
  typesDeLOnglet,
} from "@/lib/moderation";

const retire = {
  etat: "depublie" as const,
  brouillon_equipe: false,
  edition_possible: true,
  republication_possible: true,
  renvoi_possible: true,
};

describe("actionsRetire (spec 074)", () => {
  it("propose de modifier, republier et renvoyer un article retiré", () => {
    expect(actionsRetire(retire)).toEqual(["modifier", "republier", "renvoyer"]);
  });

  it("propose d'abandonner un brouillon de l'équipe", () => {
    expect(actionsRetire({ ...retire, brouillon_equipe: true })).toEqual([
      "modifier",
      "republier",
      "renvoyer",
      "abandonner",
    ]);
  });

  it("ne propose que la republication d'un commentaire retiré", () => {
    expect(actionsRetire({ ...retire, edition_possible: false, renvoi_possible: false })).toEqual([
      "republier",
    ]);
  });

  it("ne propose que le renvoi quand l'auteur retravaillait son contenu", () => {
    expect(
      actionsRetire({ ...retire, edition_possible: false, republication_possible: false }),
    ).toEqual(["renvoyer"]);
  });

  it("ne propose rien sans droit, ni sur un contenu qui n'est pas retiré", () => {
    expect(
      actionsRetire({
        ...retire,
        edition_possible: false,
        republication_possible: false,
        renvoi_possible: false,
      }),
    ).toEqual([]);
    expect(actionsRetire({ ...retire, etat: "publie" })).toEqual([]);
  });
});

describe("la file de modération (spec 078)", () => {
  const codes = (onglet: Parameters<typeof typesDeLOnglet>[0]) =>
    typesDeLOnglet(onglet).map((t) => t.code);

  it("range les commentaires et les partages dans leur propre onglet", () => {
    expect(codes("automatiques")).toEqual(["commentaire", "partage"]);
    expect(codes("en_attente")).not.toContain("commentaire");
    expect(codes("publie")).not.toContain("partage");
    // Un message de forum public se relit avant de paraître.
    expect(codes("en_attente")).toContain("message_forum");
    expect(codes("depublie")).toEqual(
      expect.arrayContaining(["article", "commentaire", "partage"]),
    );
  });

  it("ne garde de l'adresse que des filtres valides", () => {
    const iesg = "11111111-1111-4111-8111-111111111111";
    expect(
      lireRecherche({
        etat: "publie",
        type: "article",
        q: "épidémie",
        profil: "collaborateur",
        iesg,
        version: "nouvelle",
        photos: "avec",
        du: "2026-12-01",
        ordre: "ancien",
        page: "3",
      }),
    ).toEqual({
      etat: "publie",
      type: "article",
      q: "épidémie",
      profil: "collaborateur",
      iesg,
      version: "nouvelle",
      photos: "avec",
      du: "2026-12-01",
      ordre: "ancien",
      page: 3,
    });
    expect(
      lireRecherche({
        etat: "brouillon",
        type: "inconnu",
        q: "  ",
        profil: "toString",
        iesg: "abc",
        version: "x",
        photos: 1,
        du: "2026-02-31",
        ordre: "recent",
        page: "1",
      }),
    ).toEqual({});
  });

  it("ignore une date de fin qui précède le début", () => {
    expect(lireRecherche({ du: "2026-12-10", au: "2026-12-01" })).toEqual({ du: "2026-12-10" });
  });

  it("mène une ancienne adresse de commentaires à leur onglet", () => {
    expect(lireRecherche({ type: "commentaire", etat: "publie" })).toEqual({
      etat: "automatiques",
      type: "commentaire",
    });
    expect(lireRecherche({ type: "message_forum", etat: "publie" })).toEqual({
      etat: "publie",
      type: "message_forum",
    });
    expect(lireRecherche({ type: "partage", etat: "depublie" })).toEqual({
      etat: "depublie",
      type: "partage",
    });
  });

  it("garde les filtres d'un onglet à l'autre, sauf le type absent et la page", () => {
    const depart = { type: "article", q: "eau", ordre: "ancien", page: 2 } as const;
    expect(changerDOnglet(depart, "publie")).toEqual({
      etat: "publie",
      type: "article",
      q: "eau",
      ordre: "ancien",
    });
    expect(changerDOnglet(depart, "automatiques")).toEqual({
      etat: "automatiques",
      q: "eau",
      ordre: "ancien",
    });
    // Un commentaire n'a ni axe, ni photo, ni nouvelle version : ces filtres videraient la liste sans raison.
    expect(
      changerDOnglet(
        { axe: "hygiene", photos: "avec", version: "nouvelle", dre: "kara" },
        "automatiques",
      ),
    ).toEqual({ etat: "automatiques", dre: "kara" });
    // Et le retour à « À modérer » depuis un type d'office ne reste pas bloqué dans son onglet.
    expect(changerDOnglet({ etat: "automatiques", type: "partage" }, "en_attente")).toEqual({});
  });

  it("traduit l'onglet pour l'API", () => {
    expect(parametresApi({ q: "eau" })).toEqual({ q: "eau", etat: "en_attente" });
    expect(parametresApi({ etat: "automatiques", page: 2 })).toEqual({
      automatiques: "true",
      page: 2,
    });
  });
});
