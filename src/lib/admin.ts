import type { AdminMoi, CollaborateurResume, Droit } from "@/lib/api/client";

export const cleDroit = (d: Droit) => `${d.module}:${d.action}`;
export const depuisCles = (cles: Iterable<string>): Droit[] =>
  [...cles].map((cle) => {
    const [module, action] = cle.split(":");
    return { module, action } as Droit;
  });
export const memesDroits = (a: Set<string>, b: Set<string>) =>
  a.size === b.size && [...a].every((cle) => b.has(cle));

// Spec 059 : le rôle d'un collaborateur, tel qu'on l'affiche.
export function libelleRole(
  c: Pick<CollaborateurResume, "super_admin" | "role_id" | "sur_mesure">,
  roles: { id: string; libelle: string }[],
): string {
  if (c.super_admin) return "Super-administrateur";
  const role = roles.find((r) => r.id === c.role_id);
  if (!role) return "Sur mesure";
  return c.sur_mesure ? `Sur mesure (origine : ${role.libelle})` : role.libelle;
}

// « Modération : approuver », pour une liste de droits ajoutés ou retirés.
export function libelleDroit(
  d: Droit,
  catalogue: { modules: { id: string; libelle: string }[]; actions: Record<string, string> },
): string {
  const module = catalogue.modules.find((m) => m.id === d.module)?.libelle ?? d.module;
  return `${module} : ${(catalogue.actions[d.action] ?? d.action).toLowerCase()}`;
}

// Affichage seulement : l'API vérifie chaque droit de son côté (ADR-0008).
export function peut(admin: AdminMoi, module: string, action: Droit["action"]): boolean {
  return admin.super_admin || admin.droits.some((d) => d.module === module && d.action === action);
}

// Spec 060 : activité, maintenance et référentiel touchent toute la plateforme, donc au niveau national seulement.
export const peutNational = (admin: AdminMoi, module: string, action: Droit["action"]) =>
  peut(admin, module, action) && (admin.super_admin || admin.perimetre_dre === null);

// Spec 079 : corriger les points, le barème, les semestres, les années et les clôtures ne se délègue plus.
export const peutEcrireLesPoints = (admin: AdminMoi) => admin.super_admin;

export const peutVoirInscrits = (admin: AdminMoi) =>
  peut(admin, "inscrits", "consulter") && admin.perimetre_dre === null;

export const peutExporter = (admin: AdminMoi) =>
  peut(admin, "statistiques", "exporter") ||
  (peut(admin, "inscrits", "exporter") && admin.perimetre_dre === null);

export const STATUTS_COLLABORATEUR: Record<
  CollaborateurResume["statut"],
  { libelle: string; classe: string }
> = {
  invitation_envoyee: { libelle: "Invitation envoyée", classe: "bg-sky/15 text-sky" },
  invitation_expiree: {
    libelle: "Invitation expirée ou annulée",
    classe: "bg-tangerine/15 text-tangerine",
  },
  actif: {
    libelle: "Actif",
    classe:
      "bg-[color-mix(in_oklch,var(--primary)_14%,white)] text-[color-mix(in_oklch,var(--primary)_70%,black)]",
  },
  suspendu: { libelle: "Suspendu", classe: "bg-sun/30 text-ink" },
  revoque: { libelle: "Révoqué", classe: "bg-logo-red/10 text-logo-red" },
};

export const STATUTS_COMPTE = {
  actif: STATUTS_COLLABORATEUR.actif,
  suspendu: STATUTS_COLLABORATEUR.suspendu,
  revoque: STATUTS_COLLABORATEUR.revoque,
  // Spec 063 : suppression demandée (30 jours pour changer d'avis), puis données effacées.
  effacement: { libelle: "Suppression demandée", classe: "bg-tangerine/15 text-tangerine" },
  efface: { libelle: "Effacé", classe: "bg-muted text-muted-foreground" },
} as const;

export const PROFILS = {
  eleve: "Élève",
  encadreur: "Encadrant",
  admin: "Collaborateur",
  visiteur: "Visiteur",
  invite: "Joueur sans compte",
} as const;

// Le moteur de modération écrit « <type>_<étape> » au journal. Chaque type n'a que ses étapes possibles, pour que le
// filtre ne propose rien qui n'arrive jamais.
type Etape =
  | "soumis"
  | "approuve"
  | "publie_d_office"
  | "a_corriger"
  | "refuse"
  | "depublie"
  | "retire"
  | "republie"
  | "modifie_par_equipe"
  | "brouillon_abandonne";
const ETAPES: Record<Etape, (e: "" | "e") => string> = {
  soumis: (e) => `soumis${e}`,
  approuve: (e) => `approuvé${e}`,
  publie_d_office: (e) => `publié${e} d'office`,
  a_corriger: () => "à corriger",
  refuse: (e) => `refusé${e}`,
  depublie: (e) => `retiré${e} du site`,
  retire: (e) => `retiré${e} par son auteur`,
  // Spec 074 : un contenu retiré du site, repris par l'équipe.
  republie: (e) => `republié${e}`,
  modifie_par_equipe: (e) => `retiré${e}, modifié${e} par l'équipe`,
  brouillon_abandonne: (e) => `retiré${e}, modifications de l'équipe abandonnées`,
};
const PUBLIE: Etape[] = [
  "soumis",
  "approuve",
  "a_corriger",
  "refuse",
  "depublie",
  "retire",
  "republie",
];
// Articles et actualités : l'équipe modifie aussi un contenu retiré (spec 074).
const MODIFIABLE: Etape[] = [...PUBLIE, "modifie_par_equipe", "brouillon_abandonne"];
const RAPPORT: Etape[] = ["soumis", "approuve", "a_corriger", "refuse"];
const CONTENUS_MODERES: [code: string, libelle: string, accord: "" | "e", etapes: Etape[]][] = [
  ["article", "Article", "", MODIFIABLE],
  [
    "commentaire",
    "Commentaire",
    "",
    ["soumis", "approuve", "publie_d_office", "refuse", "depublie", "retire", "republie"],
  ],
  ["actualite", "Actualité du club", "e", MODIFIABLE],
  ["fiche_club", "Fiche du club", "e", ["soumis", "approuve", "refuse", "retire"]],
  ["evenement", "Événement", "", PUBLIE],
  ["partage", "Partage", "", ["soumis", "approuve", "publie_d_office", "refuse", "depublie"]],
  ["forum", "Forum public", "", PUBLIE],
  [
    "message_forum",
    "Message de forum",
    "",
    ["soumis", "approuve", "refuse", "depublie", "retire", "republie"],
  ],
  ["rapport_activite", "Rapport d'activité", "", RAPPORT],
  ["rapport_mensuel", "Rapport mensuel", "", RAPPORT],
  ["bilan_semestriel", "Bilan semestriel", "", RAPPORT],
  // Articles de l'équipe nationale (spec 061) : « retiré par son auteur » est la reprise d'une relecture.
  ["article_equipe", "Article de l'équipe", "", PUBLIE],
];
const ACTIONS_MODERATION = Object.fromEntries(
  CONTENUS_MODERES.flatMap(([code, libelle, accord, etapes]) =>
    etapes.map((etape) => [`${code}_${etape}`, `${libelle} ${ETAPES[etape](accord)}`]),
  ),
);

// Libellés des actions du journal d'audit. `src/test/journal.test.ts` vérifie que chaque action de l'API en a un.
export const ACTIONS_JOURNAL: Record<string, string> = {
  connexion: "Connexion",
  echec_connexion: "Échec de connexion",
  echec_code_double_auth: "Code de double authentification faux",
  acces_refuse: "Accès refusé",
  fin_acces_atteinte: "Fin d'accès atteinte",
  collaborateur_invite: "Collaborateur invité",
  invitation_renvoyee: "Invitation renvoyée",
  invitation_acceptee: "Invitation acceptée",
  invitation_annulee: "Invitation annulée",
  droits_modifies: "Droits modifiés",
  droits_revus: "Droits revus",
  collaborateur_suspendu: "Collaborateur suspendu",
  collaborateur_reactive: "Collaborateur réactivé",
  collaborateur_revoque: "Collaborateur révoqué",
  collaborateur_lien_mot_de_passe: "Lien de mot de passe envoyé à un collaborateur",
  collaborateur_compte_modifie: "Compte d'un collaborateur modifié",
  collaborateur_email_demande: "Changement d'adresse d'un collaborateur demandé",
  collaborateur_email_annule: "Changement d'adresse d'un collaborateur annulé",
  collaborateur_email_change: "Adresse d'un collaborateur changée",
  role_cree: "Rôle créé",
  role_modifie: "Rôle modifié",
  role_desactive: "Rôle désactivé",
  role_reactive: "Rôle réactivé",
  super_admin_nomme: "Super-administrateur nommé",
  super_admin_retire: "Super-administrateur retiré",
  double_auth_activee: "Double authentification activée",
  double_auth_reinitialisee: "Double authentification réinitialisée",
  referentiel_cree: "Référentiel : élément créé",
  referentiel_modifie: "Référentiel : élément modifié",
  referentiel_desactive: "Référentiel : élément désactivé",
  referentiel_reactive: "Référentiel : élément réactivé",
  codes_secours_regeneres: "Codes de secours régénérés",
  inscrit_suspendu: "Inscrit suspendu",
  inscrit_reactive: "Inscrit réactivé",
  effacement_demande: "Suppression du compte demandée",
  effacement_annule: "Suppression du compte annulée",
  compte_efface: "Compte effacé",
  demande_ouverte: "Demande à valider ouverte",
  demande_annulee: "Demande à valider retirée",
  demande_validee: "Demande validée",
  demande_refusee: "Demande refusée",
  demande_caduque: "Demande devenue sans objet",
  classement_sorti: "Sorti du classement",
  classement_remis: "Remis au classement",
  classements_masques: "Masqué des classements publics",
  classements_montres: "Réaffiché dans les classements publics",
  inscription_eleve: "Inscription d'un élève",
  inscription_visiteur: "Inscription d'un visiteur",
  email_confirme: "Adresse e-mail confirmée",
  fiche_eleve_modifiee: "Fiche d'adhésion modifiée par l'élève",
  fiche_eleve_consultee: "Fiche d'adhésion consultée",
  profil_eleve_modifie: "Profil d'élève modifié",
  profil_modifie_par_equipe: "Profil modifié par l'équipe",
  pseudonyme_impose: "Pseudonyme imposé",
  mot_de_passe_change: "Mot de passe changé",
  mot_de_passe_reinitialise: "Mot de passe réinitialisé",
  annonce_creee: "Annonce créée",
  annonce_modifiee: "Annonce modifiée",
  annonce_image_remplacee: "Image d'annonce remplacée",
  annonce_arretee: "Annonce arrêtée",
  annonce_supprimee: "Annonce supprimée",
  genie_edition_creee: "Édition Génie Imhotep créée",
  genie_edition_modifiee: "Édition Génie Imhotep modifiée",
  genie_inscription_envoyee: "Inscription Génie Imhotep envoyée par un club",
  genie_inscription_validee: "Inscription Génie Imhotep validée",
  genie_inscription_renvoyee: "Inscription Génie Imhotep renvoyée au club",
  genie_export: "Participants Génie Imhotep exportés",
  genie_edition_close: "Édition Génie Imhotep close",
  genie_rencontre_saisie: "Rencontre Génie Imhotep saisie",
  genie_rencontre_corrigee: "Rencontre Génie Imhotep corrigée",
  genie_rencontre_supprimee: "Rencontre Génie Imhotep supprimée",
  genie_qualification_ajoutee: "Club Génie Imhotep qualifié sans rencontre",
  genie_qualification_retiree: "Qualification Génie Imhotep retirée",
  genie_prime_ajoute: "Joueur Génie Imhotep primé",
  genie_prime_retire: "Prime Génie Imhotep retirée",
  forum_cree: "Forum créé",
  forum_modifie: "Forum privé modifié",
  forum_clos: "Forum clos",
  forum_rouvert: "Forum rouvert",
  forum_prive_retire: "Forum privé retiré",
  forum_prive_consulte: "Forum privé consulté par l'équipe",
  forum_message_retire: "Message d'un forum privé retiré",
  forum_message_retabli: "Message d'un forum privé rétabli",
  forum_signalement_classe: "Signalement d'un message de forum classé",
  forum_exclusion: "Élève exclu d'un forum",
  forum_exclusion_levee: "Exclusion d'un forum levée",
  semestre_cree: "Semestre créé",
  semestre_modifie: "Semestre modifié",
  bareme_modifie: "Barème modifié",
  etablissement_remplace: "Établissement proposé remplacé",
  etablissement_fusionne: "Établissements fusionnés",
  club_fusionne: "Club fusionné",
  doublon_ecarte: "Doublon écarté",
  doublon_retabli: "Doublon rétabli",
  export_suivi_certification: "Export du suivi des certifications",
  inscription_encadreur: "Inscription d'un encadrant",
  profil_encadreur_modifie: "Profil d'encadrant modifié",
  encadreur_change_etablissement: "Changement d'établissement à valider",
  encadreur_active: "Encadrant activé",
  encadreur_refuse: "Encadrant refusé",
  encadreur_redemande: "Demande d'encadrant renvoyée",
  demande_club: "Demande de club",
  club_active: "Club activé",
  club_refuse: "Club refusé",
  club_redemande: "Demande de club renvoyée",
  club_passation_proposee: "Passation de présidence proposée",
  club_passation: "Président du club désigné",
  club_poste_attribue: "Poste du bureau attribué",
  club_poste_retire: "Poste du bureau retiré",
  club_passation_refusee: "Passation de présidence refusée",
  club_passation_annulee: "Passation de présidence annulée",
  export_demande: "Export demandé",
  export_telecharge: "Export téléchargé",
  super_admin_cree_en_ligne_de_commande: "Super-administrateur créé",
  points_corriges: "Score corrigé",
  points_annules: "Ligne de points annulée",
  semestre_gele: "Semestre gelé",
  semestre_regele: "Semestre regelé",
  candidat_ecarte: "Candidat au Top 3 écarté",
  candidat_reintegre: "Candidat au Top 3 réintégré",
  cloture_validee: "Top 3 validé",
  validation_annulee: "Validation du Top 3 annulée",
  palmares_publie: "Palmarès publié",
  rapports_exportes: "Archive des rapports exportée",
  // Spec 039.
  lien_mot_de_passe_envoye: "Lien « mot de passe oublié » préparé pour l'envoi",
  mot_de_passe_choisi: "Mot de passe choisi depuis un lien",
  carte_suspendue: "Carte suspendue",
  carte_reactivee: "Carte réactivée",
  // Spec 041.
  article_equipe_cree: "Article de l'équipe créé",
  article_equipe_modifie: "Article de l'équipe modifié",
  article_a_la_une: "Article mis à la une",
  article_retire_de_la_une: "Article retiré de la une",
  evenement_cree: "Événement de l'équipe publié",
  evenement_modifie: "Événement de l'équipe modifié",
  evenement_annule: "Événement annulé",
  // Spec 047.
  maintenance_activee: "Maintenance activée",
  maintenance_desactivee: "Maintenance désactivée",
  annonce_activee: "Annonce du site officiel activée",
  annonce_desactivee: "Annonce du site officiel désactivée",
  // Contenus modérés (specs 023 à 026, 038, 041 et 044) et leurs photos.
  ...ACTIONS_MODERATION,
  photo_ajoutee: "Photo ajoutée",
  photo_retiree: "Photo retirée",
  photo_remplacee: "Photo remplacée",
  photo_modifiee: "Photo modifiée (légende, couverture ou ordre)",
  club_fiche_modifiee: "Fiche du club mise à jour",
  // Affiliations, rattachements et désistements (specs 020 et 033).
  adhesion_validee: "Affiliation confirmée",
  adhesion_refusee: "Affiliation refusée",
  adhesion_retiree: "Affiliation retirée",
  adhesion_redemandee: "Affiliation redemandée",
  rattachement_retire: "Rattachement d'encadrant retiré",
  desistement_signale: "Désistement signalé",
  desistement_confirme: "Désistement confirmé",
  desistement_rejete: "Désistement rejeté",
  club_declare_terrain: "Club déclaré sur le terrain",
  club_non_declare_terrain: "Déclaration sur le terrain retirée",
  // Quiz (spec 027).
  quiz_cree: "Quiz créé",
  quiz_modifie: "Quiz modifié",
  quiz_question_ajoutee: "Question de quiz ajoutée",
  quiz_question_modifiee: "Question de quiz modifiée",
  quiz_question_retiree: "Question de quiz retirée",
  quiz_soumis: "Quiz soumis pour publication",
  quiz_repris: "Quiz repris en brouillon",
  quiz_approuve: "Quiz publié",
  quiz_refuse: "Quiz refusé",
  quiz_depublie: "Quiz dépublié",
  quiz_parametres_modifies: "Paramètres des quiz modifiés",
  // Certification (spec 029).
  certificat_revoque: "Certificat révoqué",
  certificat_reemis: "Certificat réémis",
  certification_regles_modifiees: "Règles des badges modifiées",
  // Bibliothèque (spec 028).
  bibliotheque_creee: "Ressource créée",
  bibliotheque_modifiee: "Ressource modifiée",
  bibliotheque_fichier_depose: "PDF de ressource déposé",
  bibliotheque_couverture_deposee: "Couverture de ressource déposée",
  bibliotheque_couverture_retiree: "Couverture de ressource retirée",
  bibliotheque_supprimee: "Ressource supprimée",
  bibliotheque_reprise: "Ressource reprise en brouillon",
  bibliotheque_publiee: "Ressource publiée",
  bibliotheque_depubliee: "Ressource dépubliée",
  // Entrées écrites avant la spec 073, qui a retiré la file de validation : gardées pour relire le journal.
  bibliotheque_soumise: "Ressource soumise pour publication",
  bibliotheque_approuvee: "Ressource publiée après validation",
  bibliotheque_publiee_directement: "Ressource publiée directement",
  bibliotheque_refusee: "Ressource refusée",
  // Années et statut des élèves (specs 034 et 053), suivi d'activité (spec 051).
  annee_creee: "Année académique créée",
  annee_cloturee: "Année académique clôturée",
  ancien_eleve: "Passage en ancien élève",
  activite_exportee: "Suivi d'activité exporté",
  // Comptes de test, jamais en production.
  comptes_de_test_prepares: "Comptes de test préparés",
  comptes_de_developpement_prepares: "Comptes de développement préparés",
  // Commande de retrait des données de test (spec 070).
  club_president_retire: "Présidence retirée (données de test)",
  donnees_de_test_retirees: "Données de test retirées de la production",
  // Actions que l'API n'écrit plus : le journal, inaltérable, les garde (specs 020, 033 et 053).
  adhesion_demandee: "Affiliation demandée",
  adhesion_confirmee: "Affiliation confirmée par le président",
  rattachement_demande: "Rattachement demandé",
  rattachement_confirme: "Rattachement confirmé",
  rattachement_valide: "Rattachement validé",
  rattachement_refuse: "Rattachement refusé",
  club_president_propose: "Président proposé",
  club_passation_confirmee: "Passation de présidence confirmée",
  club_passation_sans_encadreur: "Passation de présidence sans encadrant",
};

// Le nom d'un détail du journal, quand le nom technique ne se lit pas tel quel.
// Le nom d'un détail du journal : les clés de l'API sont en français, sans accent ; quelques-unes se lisent mieux autrement.
const CLES_JOURNAL: Record<string, string> = {
  par_equipe: "par l'équipe",
  etat_avant: "état avant",
  apres_pseudonyme: "pseudonyme après",
  validateur_nom: "validé par",
  validateur_qualite: "qualité du validateur",
  octets: "taille (octets)",
  etablissement_propose: "établissement proposé",
};
export const libelleCleJournal = (cle: string) =>
  CLES_JOURNAL[cle] ?? cle.replace(/_id$/, "").replaceAll("_", " ");

// La valeur d'un détail du journal, lisible : une liste d'objets (les lauréats d'un Top 3) s'écrit champ par champ, et
// un objet dans un autre (l'établissement gardé d'une fusion) entre parenthèses. Un identifiant connu de l'API
// (`references`, spec 076) se lit par son nom, à toute profondeur.
export function detailJournal(
  valeur: unknown,
  references: Record<string, string> = {},
  imbrique = false,
): string {
  if (valeur === null || valeur === undefined || valeur === "") return "—";
  if (typeof valeur === "boolean") return valeur ? "oui" : "non";
  if (typeof valeur === "string" && references[valeur]) return references[valeur];
  if (typeof valeur !== "object") return String(valeur);
  const liste = Array.isArray(valeur);
  const parties = liste
    ? valeur.map((v) => detailJournal(v, references))
    : Object.entries(valeur).map(
        ([cle, v]) => `${libelleCleJournal(cle)} : ${detailJournal(v, references, true)}`,
      );
  if (parties.length === 0) return "—";
  const objets = liste && valeur.some((v) => typeof v === "object" && v !== null);
  const texte = parties.join(objets ? " ; " : ", ");
  return imbrique ? `(${texte})` : texte;
}

// Le filtre du journal, par ordre alphabétique des libellés.
export const ACTIONS_JOURNAL_TRIEES = Object.entries(ACTIONS_JOURNAL).sort(([, a], [, b]) =>
  a.localeCompare(b, "fr"),
);

const formatDate = new Intl.DateTimeFormat("fr-FR", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const formatDateHeure = new Intl.DateTimeFormat("fr-FR", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "UTC",
});

// Spec 046 : une durée en secondes, lisible d'un coup d'œil (« 45 s », « 1 min 05 s », « 2 h 10 min », « 3 j 4 h »).
export function dureeLisible(secondes: number | null | undefined): string {
  if (secondes == null) return "—";
  const dixiemes = Math.round(secondes * 10) / 10;
  if (dixiemes < 60) return `${String(dixiemes).replace(".", ",")} s`;
  const total = Math.round(secondes);
  const jours = Math.floor(total / 86400);
  const heures = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const reste = total % 60;
  if (jours > 0) return heures ? `${jours} j ${heures} h` : `${jours} j`;
  if (heures > 0)
    return minutes ? `${heures} h ${String(minutes).padStart(2, "0")} min` : `${heures} h`;
  return `${minutes} min ${String(reste).padStart(2, "0")} s`;
}

// En UTC, l'heure du Togo : le rendu serveur et le navigateur affichent le même texte.
export const dateCourte = (iso: string | null | undefined) =>
  iso ? formatDate.format(new Date(iso)) : "—";
export const dateHeure = (iso: string | null | undefined) =>
  iso ? formatDateHeure.format(new Date(iso)) : "—";
