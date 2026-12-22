// Chaque action écrite au journal d'audit par l'API a un libellé : sans lui, l'admin lit un code technique et ne peut
// pas la choisir dans le filtre. Les actions se lisent dans le code de l'API, pour qu'un oubli se voie ici. Un appel
// dont l'action n'est pas écrite en toutes lettres doit figurer dans APPELS_INDIRECTS, sinon le test échoue.
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { ACTIONS_JOURNAL } from "@/lib/admin";
import { categorieAction } from "@/lib/journal";

const API = path.resolve(__dirname, "../../backend/app");
const SOURCES = readdirSync(API, { recursive: true, encoding: "utf8" })
  .filter((f) => f.endsWith(".py"))
  .map((f) => ({
    fichier: f.replaceAll("\\", "/"),
    code: readFileSync(path.join(API, f), "utf8"),
  }));

// L'argument qui suit `journaliser(db,`, jusqu'à la virgule qui le termine (hors parenthèses et chaînes).
function deuxiemeArgument(code: string, debut: number): string {
  let profondeur = 0;
  let dansChaine = false;
  for (let i = debut; i < code.length; i++) {
    const c = code[i]!;
    if (c === '"') dansChaine = !dansChaine;
    else if (dansChaine) continue;
    else if ("([{".includes(c)) profondeur++;
    else if (")]}".includes(c) && profondeur-- === 0) return code.slice(debut, i).trim();
    else if (c === "," && profondeur === 0) return code.slice(debut, i).trim();
  }
  return "";
}

const APPELS = SOURCES.flatMap(({ fichier, code }) =>
  [...code.matchAll(/(?<!def )\bjournaliser\(\s*\w+,\s*/g)].map((m) => ({
    fichier,
    argument: deuxiemeArgument(code, m.index + m[0].length),
  })),
);
// Une chaîne, ou un choix entre deux chaînes : toutes les chaînes entre guillemets sont des actions.
const FIXE = /^"([a-z_0-9]+)"(?: if .+ else "([a-z_0-9]+)")?$/s;
const ACTIONS_FIXES = APPELS.flatMap(({ argument }) =>
  [...(FIXE.exec(argument) ?? [])].slice(1).filter(Boolean),
);

// Les appels dont l'action est construite, et toutes les actions qu'ils écrivent.
const prefixees = (fichier: string, prefixe: string) =>
  [
    ...SOURCES.find((s) => s.fichier === fichier)!.code.matchAll(/_journal\(\s*db,\s*"([a-z_]+)"/g),
  ].map(([, action]) => prefixe + action!);
const APPELS_INDIRECTS: Record<string, string[]> = {
  "admin/collaborateurs.py": [
    "collaborateur_suspendu",
    "collaborateur_reactive",
    "collaborateur_revoque",
  ],
  "annonces/service.py": prefixees("annonces/service.py", ""),
  "bibliotheque/gestion.py": prefixees("bibliotheque/gestion.py", "bibliotheque_"),
  "certification/gestion.py": prefixees("certification/gestion.py", "certificat_"),
  "quiz/banque.py": prefixees("quiz/banque.py", "quiz_"),
  "clubs/bureau.py": ["club_poste_attribue", "club_poste_retire"],
  // Spec 079 : la décision écrit « demande_<état> ».
  "validations/service.py": ["demande_validee", "demande_refusee", "demande_caduque"],
  "moderation/photos.py": ["photo_ajoutee", "photo_modifiee", "photo_remplacee", "photo_retiree"],
  "referentiel/administration.py": [
    "referentiel_cree",
    "referentiel_modifie",
    "referentiel_desactive",
    "referentiel_reactive",
  ],
  // Le moteur écrit « <type>_<étape> » : les étapes de chaque type sont vérifiées plus bas.
  "moderation/service.py": [],
  "moderation/decisions.py": [],
  // Spec 074 : l'équipe modifie un article ou une actualité retirés ; la republication passe par le moteur.
  "moderation/retires.py": ["article", "actualite"].flatMap((type) => [
    `${type}_modifie_par_equipe`,
    `${type}_brouillon_abandonne`,
  ]),
};

// Les types du moteur : `TypeContenu(code=…)`, et les options qui leur retirent des étapes.
const TYPES = [
  "article",
  "commentaire",
  "actualite",
  "fiche_club",
  "evenement",
  "partage",
  "forum",
  "message_forum",
  "rapport_activite",
  "rapport_mensuel",
  "bilan_semestriel",
  "article_equipe",
];

describe("libellés du journal d'audit", () => {
  it("lit bien les actions dans le code de l'API", () => {
    expect(APPELS.length).toBeGreaterThan(80);
    expect(ACTIONS_FIXES).toEqual(
      expect.arrayContaining(["maintenance_desactivee", "adhesion_validee", "connexion"]),
    );
    expect(APPELS_INDIRECTS["quiz/banque.py"]).toContain("quiz_approuve");
    expect(APPELS_INDIRECTS["certification/gestion.py"]).toContain("certificat_revoque");
    expect(APPELS_INDIRECTS["bibliotheque/gestion.py"]).toContain("bibliotheque_publiee");
  });

  it("aucun appel ne construit son action hors des fichiers connus", () => {
    const inconnus = APPELS.filter(
      ({ fichier, argument }) => !FIXE.test(argument) && !(fichier in APPELS_INDIRECTS),
    );
    expect(inconnus).toEqual([]);
  });

  it("chaque action a un libellé", () => {
    const actions = [...ACTIONS_FIXES, ...Object.values(APPELS_INDIRECTS).flat()];
    expect([...new Set(actions)].filter((a) => !(a in ACTIONS_JOURNAL))).toEqual([]);
  });

  // Spec 076 : le filtre « Catégorie » envoie la liste de ses actions ; une action sans catégorie serait introuvable.
  it("chaque action a une catégorie", () => {
    expect(Object.keys(ACTIONS_JOURNAL).filter((a) => !categorieAction(a))).toEqual([]);
    expect(categorieAction("rapports_exportes")).toBe("donnees");
    expect(categorieAction("rapport_activite_soumis")).toBe("contenus");
    expect(categorieAction("forum_message_retire")).toBe("forums");
    expect(categorieAction("genie_inscription_validee")).toBe("genie");
    expect(categorieAction("club_fusionne")).toBe("referentiel");
  });

  it("chaque type modéré a ses étapes, et aucun type ne manque", () => {
    // Les rapports déclarent leurs trois types dans une boucle : un seul `TypeContenu(` pour trois codes.
    const declarations = SOURCES.flatMap(({ code }) => [
      ...code.matchAll(/(?<!class )\bTypeContenu\(\s*\w+=/g),
    ]);
    expect(declarations).toHaveLength(TYPES.length - 2);
    for (const type of TYPES)
      for (const etape of ["soumis", "approuve", "refuse"])
        expect(ACTIONS_JOURNAL).toHaveProperty(`${type}_${etape}`);
    // Un contenu qui se retire du site se republie (spec 074), sauf un partage : ses points sont annulés (spec 078).
    for (const type of TYPES.filter((t) => t !== "partage" && `${t}_depublie` in ACTIONS_JOURNAL))
      expect(ACTIONS_JOURNAL).toHaveProperty(`${type}_republie`);
  });
});
