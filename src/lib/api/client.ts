import { createIsomorphicFn } from "@tanstack/react-start";
import { getRequestHeader } from "@tanstack/react-start/server";
import { remplaceeParAnnonce } from "@/lib/annonce";
import { lien, pageSansLangue } from "@/lib/langues";
import { traduireErreur } from "@/lib/erreurs";

import type { components } from "./schema.gen";

type Schemas = components["schemas"];
export type Moi = Schemas["Moi"];
// Championnat Génie Imhotep (spec 068).
export type VueGenieClub = Schemas["VueGenieClub"];
export type FicheGenie = Schemas["FicheGenie"];
export type FicheGenieEntree = Schemas["FicheGenieEntree"];
export type ParticipantGenie = Schemas["ParticipantGenie"];
export type EtatInscriptionGenie = Schemas["EtatInscriptionGenie"];
export type EditionGenieAdmin = Schemas["EditionGenieAdmin"];
export type EditionGenieEntree = Schemas["EditionGenieEntree"];
export type EditionGenieModification = Schemas["EditionGenieModification"];
export type InscriptionGenieResume = Schemas["InscriptionGenieResume"];
export type InscriptionGenieAdmin = Schemas["InscriptionGenieAdmin"];
export type EtapeGenie = Schemas["Etape"];
export type RencontreGenieAdmin = Schemas["RencontreGenieAdmin"];
export type RencontreGenieEntree = Schemas["RencontreGenieEntree"];
export type RencontreGenieModification = Schemas["RencontreGenieModification"];
export type QualificationGenieAdmin = Schemas["QualificationGenieAdmin"];
export type ResultatsGenieAdmin = Schemas["ResultatsGenieAdmin"];
export type ClubResultatGenie = Schemas["ClubResultatGenie"];
export type PrimesGenieAdmin = Schemas["PrimesGenieAdmin"];
export type PrimeGenieAdmin = Schemas["PrimeGenieAdmin"];
export type ClubGeniePublic = Schemas["ClubGeniePublic"];
export type EditionGeniePublic = Schemas["EditionGeniePublic"];
export type EditionGenieResumePublic = Schemas["EditionGenieResumePublic"];
export type EtapeCode = Schemas["EtapeCode"];
export type EtapeConfirmation = Schemas["EtapeConfirmation"];
export type AdminMoi = Schemas["AdminMoi"];
export type Catalogue = Schemas["Catalogue"];
export type Droit = Schemas["Droit"];
export type TableauDeBord = Schemas["TableauDeBord"];
export type CollaborateurResume = Schemas["CollaborateurResume"];
export type CollaborateurDetail = Schemas["CollaborateurDetail"];
export type RoleResume = Schemas["RoleResume"];
export type RoleDetail = Schemas["RoleDetail"];
export type RoleEntree = Schemas["RoleEntree"];
export type RoleModifEntree = Schemas["RoleModifEntree"];
export type ApercuRole = Schemas["ApercuRole"];
export type CompteEntree = Schemas["CompteEntree"];
export type InvitationEntree = Schemas["InvitationEntree"];
export type InvitationCree = Schemas["InvitationCree"];
export type DroitsEntree = Schemas["DroitsEntree"];
export type ActivationInfo = Schemas["ActivationInfo"];
export type Enrolement = Schemas["Enrolement"];
export type PageInscrits = Schemas["PageInscrits"];
export type ClubDuFiltre = Schemas["ClubDuFiltre"];
export type InscritDetail = Schemas["InscritDetail"];
export type ModificationInscrit = Schemas["ModificationInscrit"];
export type PointsInscrit = Schemas["PointsInscrit"];
export type QuizInscrit = Schemas["QuizInscrit"];
export type TentativeAdmin = Schemas["TentativeAdmin"];
export type DetailTentative = Schemas["DetailTentative"];
export type QuestionTentative = Schemas["QuestionTentative"];
export type CertificationInscrit = Schemas["CertificationInscrit"];
export type PageContenusInscrit = Schemas["PageContenusInscrit"];
export type EvenementJournal = Schemas["EvenementJournal"];
export type PageJournal = Schemas["PageJournal"];
export type OperationJournal = Schemas["OperationJournal"];
export type EntreeJournal = Schemas["EntreeJournal"];
export type ExportEntree = Schemas["ExportEntree"];
export type ExportResume = Schemas["ExportResume"];
export type ExportCree = Schemas["ExportCree"];
export type Apercu = Schemas["Apercu"];
export type DrePublique = Schemas["DrePublique"];
export type DreAnnuaire = Schemas["DreAnnuaire"];
export type EtablissementTrouve = Schemas["EtablissementTrouve"];
export type TypeEtablissement = Schemas["TypeEtablissement"];
export type StatutEtablissement = Schemas["StatutEtablissement"];
export type OrdreEnseignement = Schemas["OrdreEnseignement"];
export type AxePublic = Schemas["AxePublic"];
export type DreAdmin = Schemas["DreAdmin"];
export type IesgAdmin = Schemas["IesgAdmin"];
export type EtablissementAdmin = Schemas["EtablissementAdmin"];
export type PageEtablissements = Schemas["PageEtablissements"];
export type AxeAdmin = Schemas["AxeAdmin"];
export type DreCreation = Schemas["DreCreation"];
export type DreModification = Schemas["DreModification"];
export type IesgCreation = Schemas["IesgCreation"];
export type IesgModification = Schemas["IesgModification"];
export type EtablissementCreation = Schemas["EtablissementCreation"];
export type EtablissementModification = Schemas["EtablissementModification"];
export type AxeCreation = Schemas["AxeCreation"];
export type AxeModification = Schemas["AxeModification"];
export type Fusion = Schemas["Fusion"];
export type ApercuFusion = Schemas["ApercuFusion"];
export type FicheDoublon = Schemas["FicheDoublon"];
export type PaireProbable = Schemas["PaireProbable"];
export type PageDoublons = Schemas["PageDoublons"];
export type EtatInscription = Schemas["EtatInscription"];
export type InscriptionEntree = Schemas["InscriptionEntree"];
export type Classe = Schemas["Classe"];
export type EspaceEleve = Schemas["EspaceEleve"];
export type FicheEntree = Schemas["FicheEntree"];
export type FicheSortie = Schemas["FicheSortie"];
export type FicheModification = Schemas["FicheModification"];
export type Sexe = Schemas["Sexe"];
export type Reseau = Schemas["Reseau"];
export type InscriptionVisiteur = Schemas["InscriptionVisiteur"];
export type CodeEnvoye = Schemas["CodeEnvoye"];
export type EspaceVisiteur = Schemas["EspaceVisiteur"];
export type Region = Schemas["Region"];
export type ProfilModification = Schemas["ProfilModification"];
export type ResumePoints = Schemas["ResumePoints"];
export type ProfilEleveAdmin = Schemas["ProfilEleveAdmin"];
export type SemestreAdmin = Schemas["SemestreAdmin"];
export type SemestreCreation = Schemas["SemestreCreation"];
export type SemestreModification = Schemas["SemestreModification"];
export type LigneBaremeAdmin = Schemas["LigneBaremeAdmin"];
export type LigneBaremeModification = Schemas["LigneBaremeModification"];
export type InscriptionEncadreur = Schemas["InscriptionEncadreur"];
export type EspaceEncadreur = Schemas["EspaceEncadreur"];
export type ProfilEncadreurModification = Schemas["ProfilEncadreurModification"];
export type Fonction = Schemas["Fonction"];
export type EtatVerification = Schemas["EtatVerification"];
export type DemandeEncadreur = Schemas["DemandeEncadreur"];
export type FileEncadreurs = Schemas["FileEncadreurs"];
export type ProfilEncadreurAdmin = Schemas["ProfilEncadreurAdmin"];
export type ClubPublic = Schemas["ClubPublic"];
export type ClubFiche = Schemas["ClubFiche"];
export type VieDuClub = Schemas["VieDuClub"];
export type MembreFiche = Schemas["MembreFiche"];
export type ClubResume = Schemas["ClubResume"];
export type MonClub = Schemas["MonClub"];
export type EtatClub = Schemas["EtatClub"];
export type ClubInscrit = Schemas["ClubInscrit"];
export type EtablissementRattache = Schemas["EtablissementRattache"];
export type AdhesionResume = Schemas["AdhesionResume"];
export type MembreClub = Schemas["MembreClub"];
export type MembreClubAdmin = Schemas["MembreClubAdmin"];
export type EncadreurDuClub = Schemas["EncadreurDuClub"];
export type MembresDuClub = Schemas["MembresDuClub"];
export type MembresDuClubAdmin = Schemas["MembresDuClubAdmin"];
export type Poste = Schemas["Poste"];
export type PosteDuBureau = Schemas["PosteDuBureau"];
export type GroupeDuBureau = PosteDuBureau["groupe"];
export type AffiliationAValider = Schemas["AffiliationAValider"];
export type FileAffiliations = Schemas["FileAffiliations"];
export type ResultatLot = Schemas["ResultatLot"];
export type ElementLot = Schemas["ElementLot"];
export type RegionScolaire = Schemas["RegionScolaire"];
export type StatutClub = MonClubSante["statut"];
export type MonClubSante = Schemas["MonClubSante"];
export type MembreEquipe = Schemas["MembreEquipe"];
export type SignalementResume = Schemas["SignalementResume"];
export type AffiliationDuClub = Schemas["AffiliationDuClub"];
export type AffiliationsDuClub = Schemas["AffiliationsDuClub"];
export type ClubSuivi = Schemas["ClubSuivi"];
export type PageSuivi = Schemas["PageSuivi"];
export type FicheSuivi = Schemas["FicheSuivi"];
export type SignalementAdmin = Schemas["SignalementAdmin"];
export type FileDesistements = Schemas["FileDesistements"];
export type Seuils = Schemas["Seuils"];
export type Carte = Schemas["Carte"];
export type CarteRegion = Schemas["CarteRegion"];
export type CarteDre = Schemas["CarteDre"];
export type CarteIesg = Schemas["CarteIesg"];
export type CarteEtablissement = Schemas["CarteEtablissement"];
export type EtatQuelAxe = Schemas["EtatQuelAxe"];
export type PartieQuelAxe = Schemas["PartieQuelAxe"];
export type QuestionQuelAxe = Schemas["QuestionQuelAxe"];
export type ResultatQuelAxe = Schemas["ResultatQuelAxe"];
export type CodeAxe = ResultatQuelAxe["principal"];
export type DefiDuJour = Schemas["DefiDuJour"];
export type CorrectionDefi = Schemas["CorrectionDefi"];
export type ClubPodium = Schemas["ClubPodium"];
export type ChampsArticle = Schemas["ChampsArticle"];
export type ArticleEcriture = Schemas["ArticleEcriture"];
export type ArticleAuteur = Schemas["ArticleAuteur"];
export type ResumeArticleAuteur = Schemas["ResumeArticleAuteur"];
export type MesArticles = Schemas["MesArticles"];
export type EtatContenu = Schemas["EtatContenu"];
export type TypeDecision = Schemas["TypeDecision"];
export type ArticlePublic = Schemas["ArticlePublic"];
export type ResumeArticle = Schemas["ResumeArticle"];
export type ArticlesPublics = Schemas["ArticlesPublics"];
export type Signature = Schemas["Signature"];
export type FileModeration = Schemas["FileModeration"];
export type ElementFile = Schemas["ElementFile"];
export type ApercuModeration = Schemas["ApercuModeration"];
export type NotificationSortie = Schemas["NotificationSortie"];
export type Notifications = Schemas["Notifications"];
export type PhotoAuteur = Schemas["PhotoAuteur"];
export type PhotoPublique = Schemas["PhotoPublique"];
export type PhotoModeration = Schemas["PhotoModeration"];
export type CommentaireAuteur = Schemas["CommentaireAuteur"];
export type EspaceClub = Schemas["EspaceClub"];
export type PropositionFiche = Schemas["PropositionFiche"];
export type MesCommentaires = Schemas["MesCommentaires"];
export type CommentairePublic = Schemas["CommentairePublic"];
export type CommentairesPublics = Schemas["CommentairesPublics"];
export type EtatPartie = Schemas["EtatPartie"];
export type Vies = Schemas["Vies"];
export type CorrectionReponse = Schemas["CorrectionReponse"];
export type ErreurPartie = Schemas["ErreurPartie"];
export type QuestionJoueur = Schemas["QuestionJoueur"];
export type ResultatPartie = Schemas["ResultatPartie"];
export type ListeQuiz = Schemas["ListeQuiz"];
export type QuizJoueur = Schemas["QuizJoueur"];
export type EtatQuiz = Schemas["EtatQuiz"];
export type QuizBanque = Schemas["QuizBanque"];
export type QuizDetail = Schemas["QuizDetail"];
export type QuestionBanque = Schemas["QuestionBanque"];
export type QuestionEntree = Schemas["QuestionEntree"];
export type QuizEntree = Schemas["QuizEntree"];
export type ListeBanque = Schemas["ListeBanque"];
export type ParametresEntree = Schemas["ParametresEntree"];
export type ParametresSortie = Schemas["ParametresSortie"];
export type HistoriqueParametres = Schemas["HistoriqueParametres"];
export type Parcours = QuizEntree["parcours"];
export type MaCertification = Schemas["MaCertification"];
export type PlaceParcours = Schemas["PlaceParcours"];
export type BadgeParcours = Schemas["BadgeParcours"];
export type EtatCertificat = Schemas["EtatCertificat"];
export type VerificationCertificat = Schemas["Verification"];
export type MaCarte = Schemas["MaCarte"];
export type VerificationCarte = Schemas["VerificationCarte"];
export type CarteAdmin = Schemas["CarteAdmin"];
export type HistoriqueRegles = Schemas["HistoriqueRegles"];
export type ReglesEntree = Schemas["ReglesEntree"];
export type ReglesSortie = Schemas["ReglesSortie"];
export type CertificatGestion = Schemas["CertificatGestion"];
export type ListeCertificats = Schemas["ListeCertificats"];
export type ListeBadges = Schemas["ListeBadges"];
export type FiltresCandidats = Schemas["FiltresCandidats"];
export type CandidatCertification = Schemas["CandidatCertification"];
export type PageCandidats = Schemas["PageCandidats"];
export type StatistiquesCertification = Schemas["StatistiquesCertification"];
export type CategorieRessource = Schemas["CategorieRessource"];
export type EtatRessource = Schemas["EtatRessource"];
export type RessourcePublique = Schemas["RessourcePublique"];
export type BibliothequePublique = Schemas["Bibliotheque"];
export type RessourceGestion = Schemas["RessourceGestion"];
export type RessourceEntree = Schemas["RessourceEntree"];
export type ListeGestion = Schemas["ListeGestion"];
export type EtatSitePublic = Schemas["EtatSitePublic"];
export type EtatMaintenance = Schemas["EtatMaintenance"];
export type EtatAnnonce = Schemas["EtatAnnonce"];
export type MiseAJourMaintenance = Schemas["MiseAJourMaintenance"];

export const MESSAGE_SAISIE = "Vérifie le formulaire : un champ est vide, trop long ou mal rempli.";

export const MESSAGE_INDISPONIBLE =
  "Connexion impossible pour le moment. Réessaie dans quelques instants.";

export class ErreurApi extends Error {
  /** Le message tel que l'API l'a écrit, en français : pour reconnaître une erreur sans dépendre de la langue. */
  readonly messageFrancais: string;

  constructor(
    readonly statut: number,
    message: string,
    // Le motif précis d'un refus, quand l'API le donne (en-tête X-Raison) : « fin-essai » pour la limite d'essai
    // des joueurs sans compte. Un code 403 seul ne suffit pas à le savoir.
    readonly raison: string | null = null,
  ) {
    // L'API répond en français ; sur une page en anglais ou en allemand, le message suit la langue (spec 052).
    super(traduireErreur(message, statut));
    this.messageFrancais = message;
    this.name = "ErreurApi";
  }
}

// Le garde de maintenance répond 503 avec X-Raison: maintenance, à distinguer d'une panne ordinaire.
export const estMaintenance = (erreur: unknown): erreur is ErreurApi =>
  erreur instanceof ErreurApi && erreur.statut === 503 && erreur.raison === "maintenance";

/** Une page restée ouverte quand l'annonce est activée : le premier appel refusé y conduit. */
const allerAuSiteOfficiel = () => {
  if (typeof window === "undefined") return;
  if (remplaceeParAnnonce(pageSansLangue(window.location.pathname)))
    window.location.replace(lien("/site-officiel"));
};

// Dans le navigateur, /api passe par le domaine du site (ADR-0006). Pendant le rendu serveur, le site
// appelle l'API directement et lui transmet le cookie reçu du navigateur.
const envoyer = createIsomorphicFn()
  .server((chemin: string, init: RequestInit) => {
    const base = process.env["API_URL_INTERNE"] || "http://127.0.0.1:8000";
    const cookie = getRequestHeader("cookie");
    return fetch(`${base}${chemin}`, {
      ...init,
      headers: { ...init.headers, ...(cookie ? { cookie } : {}) },
      signal: AbortSignal.timeout(5000),
    });
  })
  .client((chemin: string, init: RequestInit) =>
    fetch(chemin, { ...init, signal: AbortSignal.timeout(15000) }),
  );

async function requeteApi<T>(chemin: string, init: RequestInit = {}): Promise<T> {
  let reponse: Response;
  try {
    reponse = await envoyer(chemin, init);
  } catch {
    throw new ErreurApi(0, MESSAGE_INDISPONIBLE);
  }
  if (reponse.status === 204) return undefined as T;

  const corps: unknown = await reponse.json().catch(() => null);
  if (!reponse.ok) {
    if (reponse.headers.get("X-Raison") === "site_officiel") allerAuSiteOfficiel();
    const detail = (corps as { detail?: unknown } | null)?.detail;
    // Un refus de validation (422) détaille les champs dans une liste, sans les valeurs saisies.
    const message =
      typeof detail === "string"
        ? detail
        : reponse.status === 422
          ? MESSAGE_SAISIE
          : MESSAGE_INDISPONIBLE;
    throw new ErreurApi(reponse.status, message, reponse.headers.get("x-raison"));
  }
  return corps as T;
}

// Renvoie null pour un visiteur. Une API en panne reste une erreur : ce n'est pas la même chose.
export async function chargerMoi(): Promise<Moi | null> {
  try {
    return await requeteApi<Moi>("/api/comptes/moi");
  } catch (erreur) {
    if (erreur instanceof ErreurApi && erreur.statut === 401) return null;
    throw erreur;
  }
}

function envoyerJson<T>(chemin: string, corps?: unknown, method = "POST"): Promise<T> {
  return requeteApi<T>(chemin, {
    method,
    headers: { "Content-Type": "application/json" },
    body: corps === undefined ? null : JSON.stringify(corps),
  });
}

// Les paramètres vides sont omis : l'API garde alors sa valeur par défaut.
// Une liste se répète : `action=a&action=b`.
function avecParametres(
  chemin: string,
  parametres: Record<string, string | number | readonly string[] | null | undefined>,
) {
  const recherche = new URLSearchParams();
  for (const [cle, valeur] of Object.entries(parametres)) {
    if (Array.isArray(valeur)) for (const v of valeur) recherche.append(cle, v);
    else if (valeur !== undefined && valeur !== null && valeur !== "")
      recherche.set(cle, String(valeur));
  }
  const texte = recherche.toString();
  return texte ? `${chemin}?${texte}` : chemin;
}

// Si la double authentification est active, la réponse est une étape « code » et aucune session n'est ouverte.
// Un visiteur dont l'adresse n'est pas confirmée reçoit l'étape « confirmation » et un nouveau code (spec 030).
export function connecter(
  identifiant: string,
  motDePasse: string,
): Promise<Moi | EtapeCode | EtapeConfirmation> {
  return envoyerJson<Moi | EtapeCode | EtapeConfirmation>("/api/comptes/connexion", {
    identifiant,
    mot_de_passe: motDePasse,
  });
}

export function connecterAvecCode(jeton: string, code: string): Promise<Moi> {
  return envoyerJson<Moi>("/api/comptes/connexion/code", { jeton, code });
}

export function deconnecter(): Promise<void> {
  return requeteApi<void>("/api/comptes/deconnexion", { method: "POST" });
}

// Espace administrateur (spec 015) -----------------------------------------------------------------------

export const chargerAdminMoi = () => requeteApi<AdminMoi>("/api/admin/moi");
export const chargerCatalogue = () => requeteApi<Catalogue>("/api/admin/catalogue");
export const chargerTableauDeBord = () => requeteApi<TableauDeBord>("/api/admin/tableau-de-bord");

// Suivi d'activité (spec 051) : réservé au super-administrateur, un appel par bloc ; l'export est un lien direct.
export type BlocActivite = Schemas["Bloc"];
export type NomBlocActivite = BlocActivite["bloc"];
export type PeriodeActivite = { du?: string | undefined; au?: string | undefined };
const ACTIVITE = "/api/admin/activite";
export const chargerBlocActivite = (bloc: NomBlocActivite, periode: PeriodeActivite) =>
  requeteApi<BlocActivite>(avecParametres(`${ACTIVITE}/${bloc}`, periode));
export const urlExportActivite = (bloc: NomBlocActivite, periode: PeriodeActivite) =>
  avecParametres(`${ACTIVITE}/${bloc}/export.csv`, periode);

// Mode maintenance (spec 047) : l'état public, puis la bascule réservée au super-administrateur.
export const chargerEtatSite = () => requeteApi<EtatSitePublic>("/api/etat-site");
export const chargerMaintenance = () => requeteApi<EtatMaintenance>("/api/admin/maintenance");
export const changerMaintenance = (maintenanceActive: boolean) =>
  envoyerJson<EtatMaintenance>(
    "/api/admin/maintenance",
    { maintenance_active: maintenanceActive },
    "PUT",
  );

// Annonce du site officiel (spec 054) : `null` hors preprod, où l'option n'existe pas.
const ANNONCE = "/api/admin/annonce-site-officiel";
export const chargerAnnonce = async (): Promise<EtatAnnonce | null> => {
  try {
    return await requeteApi<EtatAnnonce>(ANNONCE);
  } catch (erreur) {
    if (erreur instanceof ErreurApi && erreur.statut === 404) return null;
    throw erreur;
  }
};
export const changerAnnonce = (annonceActive: boolean) =>
  envoyerJson<EtatAnnonce>(ANNONCE, { annonce_active: annonceActive }, "PUT");

export const commencerEnrolement = () =>
  envoyerJson<Enrolement>("/api/admin/double-auth/enrolement");
export const confirmerEnrolement = (code: string) =>
  envoyerJson<{ codes: string[] }>("/api/admin/double-auth/confirmer", { code });
export const regenererCodesSecours = (code: string) =>
  envoyerJson<{ codes: string[] }>("/api/admin/double-auth/codes-secours", { code });

export const listerCollaborateurs = (filtres: Record<string, string | undefined> = {}) =>
  requeteApi<CollaborateurResume[]>(avecParametres("/api/admin/collaborateurs", filtres));
export const chargerCollaborateur = (id: string) =>
  requeteApi<CollaborateurDetail>(`/api/admin/collaborateurs/${id}`);
export const inviterCollaborateur = (entree: InvitationEntree) =>
  envoyerJson<InvitationCree>("/api/admin/collaborateurs", entree);
export const renvoyerInvitation = (id: string) =>
  envoyerJson<InvitationCree>(`/api/admin/collaborateurs/${id}/invitation`);
export const modifierDroits = (id: string, entree: DroitsEntree) =>
  envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/permissions`, entree, "PUT");
export const changerStatutCollaborateur = (
  id: string,
  action: "suspendre" | "reactiver" | "revoquer",
  motif: string,
) => envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/${action}`, { motif });
export const reinitialiserDoubleAuth = (id: string, motif: string) =>
  envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/double-auth/reinitialiser`, {
    motif,
  });
export const envoyerLienMotDePasse = (id: string, motif: string) =>
  envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/lien-mot-de-passe`, { motif });
export const annulerInvitation = (id: string, motif: string) =>
  envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/invitation/annuler`, { motif });
// Rôles, comptes et super-administrateurs (spec 059).
const ROLES = "/api/admin/roles";
export const listerRoles = () => requeteApi<RoleResume[]>(ROLES);
export const chargerRole = (id: string) => requeteApi<RoleDetail>(`${ROLES}/${id}`);
export const creerRole = (entree: RoleEntree) => envoyerJson<RoleDetail>(ROLES, entree);
export const apercevoirRole = (id: string, droits: Droit[]) =>
  envoyerJson<ApercuRole>(`${ROLES}/${id}/apercu`, { droits });
export const modifierRole = (id: string, entree: RoleModifEntree) =>
  envoyerJson<RoleDetail>(`${ROLES}/${id}`, entree, "PUT");
export const changerActifRole = (id: string, actif: boolean, motif: string) =>
  envoyerJson<RoleDetail>(`${ROLES}/${id}/${actif ? "reactiver" : "desactiver"}`, { motif });
export const modifierCompte = (id: string, entree: CompteEntree) =>
  envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/compte`, entree, "PUT");
export const changerEmailCollaborateur = (id: string, entree: Schemas["EmailEntree"]) =>
  envoyerJson<Schemas["EmailChange"]>(`/api/admin/collaborateurs/${id}/email`, entree);
export const annulerEmail = (id: string, motif: string) =>
  envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/email/annuler`, { motif });
export const nommerSuperAdmin = (id: string, entree: Schemas["SuperAdminEntree"]) =>
  envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/super-admin`, entree);
export const retirerSuperAdmin = (id: string, entree: Schemas["RetraitSuperAdminEntree"]) =>
  envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/super-admin/retirer`, entree);
export const voirConfirmationEmail = (jeton: string) =>
  envoyerJson<Schemas["ConfirmationEmailInfo"]>("/api/courriel/confirmation/info", { jeton });
export const confirmerEmailCollaborateur = (jeton: string) =>
  envoyerJson<void>("/api/courriel/confirmation", { jeton });
export const marquerRevu = (id: string) =>
  envoyerJson<CollaborateurDetail>(`/api/admin/collaborateurs/${id}/revue`);

// Le jeton voyage dans le corps de la requête : dans l'adresse, il finirait dans les journaux d'accès.
export const voirInvitation = (jeton: string) =>
  envoyerJson<ActivationInfo>("/api/activation/info", { jeton });
export const activerInvitation = (jeton: string, identifiant: string, motDePasse: string) =>
  envoyerJson<Moi>("/api/activation", { jeton, identifiant, mot_de_passe: motDePasse });

export const adminVoirFicheEleve = (id: string) =>
  requeteApi<FicheSortie>(`/api/admin/inscrits/${id}/fiche`);
export const listerInscrits = (filtres: Record<string, string | number | undefined>) =>
  requeteApi<PageInscrits>(avecParametres("/api/admin/inscrits", filtres));
export const clubsDuFiltre = (dre: string) =>
  requeteApi<ClubDuFiltre[]>(avecParametres("/api/admin/inscrits/clubs", { dre }));
export const chargerInscrit = (id: string) =>
  requeteApi<InscritDetail>(`/api/admin/inscrits/${id}`);
export const effacerInscrit = (id: string, motif: string) =>
  envoyerJson<Schemas["EffacementInscrit"]>(`/api/admin/inscrits/${id}/effacer`, { motif });
// Spec 079 : le collaborateur retire sa propre demande d'effacement, encore en attente.
export const annulerEffacementInscrit = (id: string) =>
  requeteApi<InscritDetail>(`/api/admin/inscrits/${id}/effacement`, { method: "DELETE" });
export const changerStatutInscrit = (
  id: string,
  action: "suspendre" | "reactiver",
  motif: string,
) => envoyerJson<InscritDetail>(`/api/admin/inscrits/${id}/${action}`, { motif });

export const apercuExport = (entree: ExportEntree) =>
  envoyerJson<Apercu>("/api/admin/exports/apercu", entree);
export const creerExport = (entree: ExportEntree) =>
  envoyerJson<ExportCree>("/api/admin/exports", entree);
export const historiqueExports = () => requeteApi<ExportResume[]>("/api/admin/exports");

// Spec 045 : la fiche complète d'un inscrit.
export const modifierInscrit = (id: string, entree: ModificationInscrit) =>
  envoyerJson<InscritDetail>(`/api/admin/inscrits/${id}`, entree, "PATCH");
export const chargerPointsInscrit = (
  id: string,
  filtres: Record<string, string | number | undefined>,
) => requeteApi<PointsInscrit>(avecParametres(`/api/admin/inscrits/${id}/points`, filtres));
export const chargerQuizInscrit = (
  id: string,
  filtres: Record<string, string | number | undefined>,
) => requeteApi<QuizInscrit>(avecParametres(`/api/admin/inscrits/${id}/quiz`, filtres));
export const chargerTentativeInscrit = (id: string, tentativeId: string) =>
  requeteApi<DetailTentative>(`/api/admin/inscrits/${id}/tentatives/${tentativeId}`);
export const chargerCertificationInscrit = (id: string) =>
  requeteApi<CertificationInscrit>(`/api/admin/inscrits/${id}/certification`);
export const chargerContenusInscrit = (
  id: string,
  filtres: Record<string, string | number | undefined>,
) => requeteApi<PageContenusInscrit>(avecParametres(`/api/admin/inscrits/${id}/contenus`, filtres));

export const imposerPseudonyme = (id: string, pseudonyme: string, motif: string) =>
  envoyerJson<InscritDetail>(`/api/admin/inscrits/${id}/pseudonyme`, { pseudonyme, motif });
export const reinitialiserMotDePasse = (id: string, motif: string) =>
  envoyerJson<{ mot_de_passe: string }>(`/api/admin/inscrits/${id}/mot-de-passe`, { motif });

export const chargerJournal = (
  filtres: Record<string, string | number | readonly string[] | undefined>,
) => requeteApi<PageJournal>(avecParametres("/api/admin/journal", filtres));
export const chargerEntreeJournal = (id: string) =>
  requeteApi<EntreeJournal>(`/api/admin/journal/${encodeURIComponent(id)}`);

// Référentiel (spec 016) ----------------------------------------------------------------------------------

export const chargerDre = () => requeteApi<DrePublique[]>("/api/referentiel/dre");
export const chargerAnnuaire = () => requeteApi<DreAnnuaire[]>("/api/referentiel/annuaire");
export const chercherEtablissements = (filtres: {
  recherche?: string;
  iesg?: string;
  dre?: string;
}) => requeteApi<EtablissementTrouve[]>(avecParametres("/api/referentiel/etablissements", filtres));
export const chargerAxes = () => requeteApi<AxePublic[]>("/api/referentiel/axes");

const REFERENTIEL = "/api/admin/referentiel";
export const adminListerDre = () => requeteApi<DreAdmin[]>(`${REFERENTIEL}/dre`);
export const adminCreerDre = (entree: DreCreation) =>
  envoyerJson<DreAdmin>(`${REFERENTIEL}/dre`, entree);
export const adminModifierDre = (code: string, entree: DreModification) =>
  envoyerJson<DreAdmin>(`${REFERENTIEL}/dre/${code}`, entree, "PATCH");
export const adminCreerIesg = (entree: IesgCreation) =>
  envoyerJson<IesgAdmin>(`${REFERENTIEL}/iesg`, entree);
export const adminModifierIesg = (id: string, entree: IesgModification) =>
  envoyerJson<IesgAdmin>(`${REFERENTIEL}/iesg/${id}`, entree, "PATCH");
export const adminListerEtablissements = (filtres: Record<string, string | number | undefined>) =>
  requeteApi<PageEtablissements>(avecParametres(`${REFERENTIEL}/etablissements`, filtres));
export const adminCreerEtablissement = (entree: EtablissementCreation) =>
  envoyerJson<EtablissementAdmin>(`${REFERENTIEL}/etablissements`, entree);
export const adminModifierEtablissement = (id: string, entree: EtablissementModification) =>
  envoyerJson<EtablissementAdmin>(`${REFERENTIEL}/etablissements/${id}`, entree, "PATCH");
// Fusion des doublons (spec 042) : l'établissement de la route est le gardé.
export const adminApercuFusion = (gardeId: string, absorbeId: string) =>
  requeteApi<ApercuFusion>(`${REFERENTIEL}/etablissements/${gardeId}/fusion/${absorbeId}`);
export const adminFusionnerEtablissements = (gardeId: string, entree: Fusion) =>
  envoyerJson<EtablissementAdmin>(`${REFERENTIEL}/etablissements/${gardeId}/fusionner`, entree);
export const adminDoublons = (filtres: {
  dre?: string | undefined;
  ecartees?: boolean | undefined;
}) =>
  requeteApi<PageDoublons>(
    avecParametres(`${REFERENTIEL}/etablissements/doublons`, {
      dre: filtres.dre,
      ecartees: filtres.ecartees ? "true" : undefined,
    }),
  );
export const adminEcarterDoublon = (aId: string, bId: string) =>
  envoyerJson<void>(`${REFERENTIEL}/etablissements/doublons/ecarter`, { a_id: aId, b_id: bId });
export const adminRetablirDoublon = (aId: string, bId: string) =>
  envoyerJson<void>(`${REFERENTIEL}/etablissements/doublons/retablir`, { a_id: aId, b_id: bId });
export const adminListerAxes = () => requeteApi<AxeAdmin[]>(`${REFERENTIEL}/axes`);
export const adminCreerAxe = (entree: AxeCreation) =>
  envoyerJson<AxeAdmin>(`${REFERENTIEL}/axes`, entree);
export const adminModifierAxe = (code: string, entree: AxeModification) =>
  envoyerJson<AxeAdmin>(`${REFERENTIEL}/axes/${code}`, entree, "PATCH");

// Compte élève et points (spec 017) ----------------------------------------------------------------------

export const chargerEtatInscription = () => requeteApi<EtatInscription>("/api/eleves/inscription");
export const inscrireEleve = (entree: InscriptionEntree) =>
  envoyerJson<Moi>("/api/eleves/inscription", entree);
export const chargerEspaceEleve = () => requeteApi<EspaceEleve>("/api/eleves/moi");
export const modifierProfilEleve = (entree: ProfilModification) =>
  envoyerJson<EspaceEleve>("/api/eleves/moi", entree, "PATCH");
export const chargerMaFiche = () => requeteApi<FicheSortie | null>("/api/eleves/moi/fiche");
export const enregistrerMaFiche = (entree: FicheModification) =>
  envoyerJson<FicheSortie>("/api/eleves/moi/fiche", entree, "PUT");
export const changerMotDePasse = (actuel: string, nouveau: string) =>
  envoyerJson<void>("/api/comptes/mot-de-passe", { actuel, nouveau });

// Spec 063 : effacement du compte (30 jours pour changer d'avis).
// Spec 079 : la demande part à l'équipe ; l'échéance n'est connue que si le délai court déjà.
export const demanderEffacement = (motDePasse: string) =>
  envoyerJson<{ demandee_le: string | null; effacement_prevu_le: string | null }>(
    "/api/comptes/effacement",
    {
      mot_de_passe: motDePasse,
    },
  );
export const garderMonCompte = () =>
  envoyerJson<void>("/api/comptes/effacement", undefined, "DELETE");

const POINTS = "/api/admin/points";
export const adminListerSemestres = () => requeteApi<SemestreAdmin[]>(`${POINTS}/semestres`);
export const adminCreerSemestre = (entree: SemestreCreation) =>
  envoyerJson<SemestreAdmin>(`${POINTS}/semestres`, entree);
export const adminModifierSemestre = (id: string, entree: SemestreModification) =>
  envoyerJson<SemestreAdmin>(`${POINTS}/semestres/${id}`, entree, "PATCH");
export const adminListerBareme = () => requeteApi<LigneBaremeAdmin[]>(`${POINTS}/bareme`);
// Spec 034 : les élèves aux 4 étoiles, éligibles au tirage au sort.
export type EleveGold = Schemas["EleveGold"];
export const adminListerGold = () => requeteApi<EleveGold[]>("/api/admin/jeux/gold");
export const adminModifierBareme = (code: string, entree: LigneBaremeModification) =>
  envoyerJson<LigneBaremeAdmin>(`${POINTS}/bareme/${code}`, entree, "PATCH");

// Classements, registre et corrections (spec 036) -------------------------------------------------------

export type ClassementPersonnesPublic = Schemas["ClassementPersonnesPublic"];
export type ClassementClubsPublic = Schemas["ClassementClubsPublic"];
export type ClassementPublic = ClassementPersonnesPublic | ClassementClubsPublic;
export type ClassementPersonnel = Schemas["ClassementPersonnel"];
export type RangPersonnel = Schemas["RangPersonnel"];
export type ClassementClubInterne = Schemas["ClassementClubInterne"];
export type RangClub = Schemas["RangClub"];
export type ClassementPersonnesAdmin = Schemas["ClassementPersonnesAdmin"];
export type ClassementClubsAdmin = Schemas["ClassementClubsAdmin"];
export type ClassementClubAdminInterne = Schemas["ClassementClubAdminInterne"];
export type ClassementAdmin =
  ClassementPersonnesAdmin | ClassementClubsAdmin | ClassementClubAdminInterne;
export type PageRegistre = Schemas["PageRegistre"];
export type LigneRegistre = Schemas["LigneRegistre"];
export type BeneficiairePoints = Schemas["BeneficiairePoints"];
export type CorrectionPoints = Schemas["CorrectionPoints"];

export type CategorieClassement = "eleves" | "encadreurs" | "clubs";
export type PeriodeClassement = "semestre" | "historique";
export type FiltresClassement = {
  categorie?: CategorieClassement | undefined;
  niveau?: "national" | "dre" | undefined;
  dre?: string | undefined;
  periode?: PeriodeClassement | undefined;
  page?: number | undefined;
  par_page?: number | undefined;
};

export const chargerClassementPublic = (filtres: FiltresClassement) =>
  requeteApi<ClassementPublic>(avecParametres("/api/classements", filtres));
// Les chiffres nationaux de l'accueil (section « Jeux & classement »).
export type ChiffresPublics = Schemas["ChiffresPublics"];
export const chargerChiffresAccueil = () =>
  requeteApi<ChiffresPublics>("/api/classements/chiffres");
export const chargerMonClassement = () => requeteApi<ClassementPersonnel>("/api/classements/moi");
export const chargerClassementMonClub = (filtres: {
  categorie?: "eleves" | "encadreurs";
  periode?: PeriodeClassement;
  page?: number;
  par_page?: number;
}) => requeteApi<ClassementClubInterne>(avecParametres("/api/classements/mon-club", filtres));
export const chargerRangMonClub = () => requeteApi<RangClub>("/api/classements/mon-club/rang");

export type FiltresRegistre = {
  semestre_id?: string | undefined;
  annee_id?: string | undefined;
  du?: string | undefined;
  au?: string | undefined;
  action?: string | undefined;
  beneficiaire?: "eleve" | "encadreur" | undefined;
  club_id?: string | undefined;
  correction?: "true" | "false" | undefined;
  recherche?: string | undefined;
  // Spec 045 : les lignes d'une seule personne, depuis sa fiche d'inscrit.
  utilisateur_id?: string | undefined;
  page?: number | undefined;
  par_page?: number | undefined;
};

export const adminListerRegistre = (filtres: FiltresRegistre) =>
  requeteApi<PageRegistre>(avecParametres(`${POINTS}/registre`, filtres));
export const adminChercherBeneficiaires = (q: string) =>
  requeteApi<BeneficiairePoints[]>(avecParametres(`${POINTS}/beneficiaires`, { q }));
export const adminCorrigerPoints = (entree: CorrectionPoints) =>
  envoyerJson<LigneRegistre>(`${POINTS}/corrections`, entree);
export const adminAnnulerLigne = (id: string, motif: string) =>
  envoyerJson<LigneRegistre>(`${POINTS}/lignes/${id}/annulation`, { motif });
export const adminClassements = (filtres: FiltresClassement & { club_id?: string }) =>
  requeteApi<ClassementAdmin>(avecParametres(`${POINTS}/classements`, filtres));

// Clôtures de semestre et palmarès (spec 037) -------------------------------------------------------------

export type ClotureResume = Schemas["ClotureResume"];
export type ClotureDetail = Schemas["ClotureDetail"];
export type CandidatAdmin = Schemas["CandidatAdmin"];
export type LaureatAdmin = Schemas["LaureatAdmin"];
export type PalmaresPublic = Schemas["PalmaresPublic"];
export type Distinction = Schemas["Distinction"];

const CLOTURES = `${POINTS}/clotures`;
export const adminListerClotures = () => requeteApi<ClotureResume[]>(CLOTURES);
export const adminCloture = (semestreId: string) =>
  requeteApi<ClotureDetail>(`${CLOTURES}/${semestreId}`);
export const adminGelerSemestre = (semestreId: string) =>
  envoyerJson<ClotureDetail>(`${CLOTURES}/${semestreId}/gel`);
export const adminEcarterCandidat = (semestreId: string, utilisateurId: string, motif: string) =>
  envoyerJson<ClotureDetail>(`${CLOTURES}/${semestreId}/candidats/${utilisateurId}/ecart`, {
    motif,
  });
export const adminReintegrerCandidat = (semestreId: string, utilisateurId: string) =>
  envoyerJson<ClotureDetail>(`${CLOTURES}/${semestreId}/candidats/${utilisateurId}/reintegration`);
export const adminValiderCloture = (semestreId: string) =>
  envoyerJson<ClotureDetail>(`${CLOTURES}/${semestreId}/validation`);
export const adminAnnulerValidation = (semestreId: string, motif: string) =>
  envoyerJson<ClotureDetail>(`${CLOTURES}/${semestreId}/annulation-validation`, { motif });
export const adminPublierCloture = (semestreId: string) =>
  envoyerJson<ClotureDetail>(`${CLOTURES}/${semestreId}/publication`);
export const chargerPalmares = () => requeteApi<PalmaresPublic>("/api/palmares");

// Compte encadreur (spec 018) ----------------------------------------------------------------------------

export const inscrireEncadreur = (entree: InscriptionEncadreur) =>
  envoyerJson<Moi>("/api/encadreurs/inscription", entree);
export const chargerEspaceEncadreur = () => requeteApi<EspaceEncadreur>("/api/encadreurs/moi");
export const modifierProfilEncadreur = (entree: ProfilEncadreurModification) =>
  envoyerJson<EspaceEncadreur>("/api/encadreurs/moi", entree, "PATCH");
export const renvoyerDemandeEncadreur = () =>
  envoyerJson<EspaceEncadreur>("/api/encadreurs/moi/renvoyer");

// Compte visiteur (spec 030) -----------------------------------------------------------------------------

export const inscrireVisiteur = (entree: InscriptionVisiteur) =>
  envoyerJson<CodeEnvoye>("/api/visiteurs/inscription", entree);
export const confirmerEmail = (email: string, code: string) =>
  envoyerJson<Moi>("/api/visiteurs/confirmation", { email, code });
export const renvoyerCode = (email: string) =>
  envoyerJson<{ code_de_test?: string | null }>("/api/visiteurs/confirmation/renvoi", { email });
export const chargerEspaceVisiteur = () => requeteApi<EspaceVisiteur>("/api/visiteurs/moi");

const ENCADREURS = "/api/admin/encadreurs";
export const adminFileEncadreurs = (etat: EtatVerification) =>
  requeteApi<FileEncadreurs>(avecParametres(ENCADREURS, { etat }));
export const adminActiverEncadreur = (id: string, version: number) =>
  envoyerJson<DemandeEncadreur>(`${ENCADREURS}/${id}/activer`, { version });
export const adminRefuserEncadreur = (id: string, version: number, motif: string) =>
  envoyerJson<DemandeEncadreur>(`${ENCADREURS}/${id}/refuser`, { version, motif });

// Clubs (specs 019, 020 et 033) : un club naît et s'active seul (3 encadreurs + 21 élèves confirmés) -------------

export const chargerMonClub = () => requeteApi<MonClub>("/api/clubs/moi");
export const redemanderAffiliation = () => envoyerJson<MonClub>("/api/clubs/moi/affiliation");
export const chargerClubsPublics = () => requeteApi<ClubPublic[]>("/api/clubs");
export const chargerCarteClubs = () => requeteApi<Carte>("/api/clubs/carte");
export const chargerFicheClub = (id: string) => requeteApi<ClubFiche>(`/api/clubs/${id}`);
export const chargerClubParEtablissement = (etablissementId: string) =>
  requeteApi<ClubPublic | undefined>(
    avecParametres("/api/clubs/par-etablissement", { etablissement_id: etablissementId }),
  );

const club = (id: string) => `/api/clubs/${id}`;
export const chargerMembres = (clubId: string) =>
  requeteApi<MembresDuClub>(`${club(clubId)}/membres`);
// Membres et bureau sur la fiche du club (spec 070, ADR-0022) : réservé au cercle du club, 404 pour les autres.
export const chargerVieDuClub = (clubId: string) => requeteApi<VieDuClub>(`${club(clubId)}/vie`);
// « Mon Club Santé » de l'encadreur (spec 033).
const MON_CLUB_SANTE = "/api/clubs/mon-club-sante";
export const chargerMonClubSante = () => requeteApi<MonClubSante>(MON_CLUB_SANTE);
export const chargerAffiliationsDuClub = () =>
  requeteApi<AffiliationsDuClub>(`${MON_CLUB_SANTE}/affiliations`);
export const deciderAffiliation = (
  id: string,
  decision: "confirmer" | "refuser" | "retirer",
  version: number,
  motif?: string,
) =>
  envoyerJson<AffiliationsDuClub>(
    `${MON_CLUB_SANTE}/affiliations/${id}/${decision}`,
    decision === "confirmer" ? { version } : { version, motif },
  );
// Spec 079 : retire la demande de retrait encore en attente de l'équipe.
export const annulerRetraitAffiliation = (id: string) =>
  requeteApi<AffiliationsDuClub>(`${MON_CLUB_SANTE}/affiliations/${id}/retrait`, {
    method: "DELETE",
  });
export const signalerDesistement = (encadreurId: string, motif: string) =>
  envoyerJson<SignalementResume>(`${MON_CLUB_SANTE}/desistements`, {
    encadreur_id: encadreurId,
    motif,
  });
export const designerPresident = (affiliationId: string) =>
  envoyerJson<MonClubSante>(
    `${MON_CLUB_SANTE}/president`,
    { affiliation_id: affiliationId },
    "PUT",
  );
export const attribuerPoste = (poste: Poste, affiliationId: string) =>
  envoyerJson<MonClubSante>(
    `${MON_CLUB_SANTE}/bureau/${poste}`,
    { affiliation_id: affiliationId },
    "PUT",
  );
export const retirerPoste = (poste: Poste) =>
  requeteApi<MonClubSante>(`${MON_CLUB_SANTE}/bureau/${poste}`, { method: "DELETE" });

// Suivi des clubs par l'équipe (spec 033).
const CLUBS_ADMIN = "/api/admin/clubs";
export type FiltresSuivi = {
  statut?: StatutClub | undefined;
  region?: RegionScolaire | undefined;
  dre?: string | undefined;
  recherche?: string | undefined;
  terrain?: boolean | undefined;
  page?: number | undefined;
};
export const adminSuiviClubs = (filtres: FiltresSuivi) =>
  requeteApi<PageSuivi>(
    avecParametres(`${CLUBS_ADMIN}/suivi`, {
      statut: filtres.statut,
      region: filtres.region,
      dre: filtres.dre,
      recherche: filtres.recherche || undefined,
      terrain: filtres.terrain === undefined ? undefined : String(filtres.terrain),
      page: filtres.page ? String(filtres.page) : undefined,
    }),
  );
export const adminFicheSuivi = (id: string) => requeteApi<FicheSuivi>(`${CLUBS_ADMIN}/${id}/suivi`);
export const adminDeclarerTerrain = (id: string, declare: boolean, note: string, version: number) =>
  envoyerJson<FicheSuivi>(`${CLUBS_ADMIN}/${id}/terrain`, {
    declare,
    note: note.trim() || null,
    version,
  });
export const adminSeuilsClubs = () => requeteApi<Seuils>(`${CLUBS_ADMIN}/seuils`);
export const adminFileDesistements = () =>
  requeteApi<FileDesistements>(`${CLUBS_ADMIN}/desistements`);
export const adminDeciderDesistement = (
  id: string,
  decision: "confirmer" | "rejeter",
  version: number,
  motif?: string,
) =>
  envoyerJson<FileDesistements>(
    `${CLUBS_ADMIN}/desistements/${id}/${decision}`,
    decision === "rejeter" ? { version, motif } : { version },
  );
// En secours, dans un club sans encadreur actif (spec 053).
export const adminMembresDuClub = (id: string) =>
  requeteApi<MembresDuClubAdmin>(`${CLUBS_ADMIN}/${id}/membres`);
export const adminAnnulerRetrait = (id: string, affiliationId: string) =>
  requeteApi<FicheSuivi>(`${CLUBS_ADMIN}/${id}/membres/${affiliationId}/retrait`, {
    method: "DELETE",
  });
export const adminDesignerPresident = (id: string, affiliationId: string) =>
  envoyerJson<FicheSuivi>(
    `${CLUBS_ADMIN}/${id}/president`,
    { affiliation_id: affiliationId },
    "PUT",
  );
// Retrait d'un élève confirmé par l'équipe, avec un motif (spec 064).
export const adminRetirerMembre = (
  id: string,
  affiliationId: string,
  version: number,
  motif: string,
) =>
  envoyerJson<FicheSuivi>(`${CLUBS_ADMIN}/${id}/membres/${affiliationId}/retirer`, {
    motif,
    version,
  });
export const adminFileAffiliations = () =>
  requeteApi<FileAffiliations>(`${CLUBS_ADMIN}/affiliations`);
export const adminDeciderAffiliations = (
  decision: "valider" | "refuser",
  elements: ElementLot[],
  motif?: string,
) =>
  envoyerJson<ResultatLot>(
    `${CLUBS_ADMIN}/affiliations/${decision}`,
    decision === "refuser" ? { elements, motif } : { elements },
  );

// Jeux de l'accueil (spec 021). « Quel axe » est réservé aux élèves actifs : l'API répond 401 ou 403 sinon.
// Ses parties sont gardées par l'API, 3 au plus par élève (spec 032).
const QUEL_AXE = "/api/jeux/quel-axe";
export const etatQuelAxe = () => requeteApi<EtatQuelAxe>(QUEL_AXE);
export const commencerQuelAxe = () => envoyerJson<PartieQuelAxe>(`${QUEL_AXE}/parties`);
export const repondreQuelAxe = (partie: string, numero: number, lettre: string) =>
  envoyerJson<PartieQuelAxe>(`${QUEL_AXE}/parties/${partie}/reponses/${numero}`, { lettre }, "PUT");
export const terminerQuelAxe = (partie: string) =>
  envoyerJson<PartieQuelAxe>(`${QUEL_AXE}/parties/${partie}/fin`);
export const chargerDefiDuJour = () => requeteApi<DefiDuJour>("/api/jeux/defi-du-jour");
export const corrigerDefi = (id: string, choix: number) =>
  envoyerJson<CorrectionDefi>(`/api/jeux/defis/${id}/reponse`, { choix });
export const chargerPodiumClubs = () => requeteApi<ClubPodium[]>("/api/clubs/podium");

// Articles (spec 023) : rédaction par l'auteur, lecture publique, modération. Les actualités du club (spec 026)
// passent par les mêmes routes, sous /clubs/moi/actualites : chaque fonction prend la nature du contenu.
// Les articles de l'équipe (spec 061) aussi, sous /admin/articles, avec la nature « equipe ».
export type Nature = "article" | "actualite" | "equipe";
const REDACTION: Record<Nature, string> = {
  article: "/api/mes-articles",
  actualite: "/api/clubs/moi/actualites",
  equipe: "/api/admin/articles",
};
export const chargerMesArticles = (nature: Nature = "article") =>
  requeteApi<MesArticles>(REDACTION[nature]);
export const chargerMonArticle = (id: string, nature: Nature = "article") =>
  requeteApi<ArticleAuteur>(`${REDACTION[nature]}/${id}`);
export const creerArticle = (entree: ArticleEcriture, nature: Nature = "article") =>
  envoyerJson<ArticleAuteur>(REDACTION[nature], entree);
export const modifierArticle = (id: string, entree: ArticleEcriture, nature: Nature = "article") =>
  envoyerJson<ArticleAuteur>(`${REDACTION[nature]}/${id}`, entree, "PATCH");
export const soumettreArticle = (id: string, version: number, nature: Nature = "article") =>
  envoyerJson<ArticleAuteur>(`${REDACTION[nature]}/${id}/soumettre`, { version });
// Retirer de la file : pour l'équipe, la route s'appelle « reprendre » (« retirer » y retire du site).
export const retirerArticle = (id: string, version: number, nature: Nature = "article") =>
  envoyerJson<ArticleAuteur>(
    `${REDACTION[nature]}/${id}/${nature === "equipe" ? "reprendre" : "retirer"}`,
    { version },
  );
export const supprimerArticle = (id: string, nature: Nature = "article") =>
  envoyerJson<void>(`${REDACTION[nature]}/${id}`, undefined, "DELETE");

// `une` : l'article à la une à part, en page 1 (spec 061) ; la liste ne le répète pas.
export const chargerArticles = (
  filtres: {
    page?: number | undefined;
    axe?: string | undefined;
    taille?: number;
    une?: boolean;
  } = {},
) =>
  requeteApi<ArticlesPublics>(
    avecParametres("/api/articles", { ...filtres, une: filtres.une ? "true" : undefined }),
  );

// Articles de l'équipe nationale (spec 061) : liste, publication directe, retrait du site et article à la une.
export type ArticleEquipe = Schemas["ArticleEquipe"];
export type ArticlesEquipe = Schemas["ArticlesEquipe"];
export type ResumeArticleEquipe = Schemas["ResumeArticleEquipe"];
const ARTICLES_EQUIPE = REDACTION.equipe;
export const chargerArticlesEquipe = (etat?: string) =>
  requeteApi<ArticlesEquipe>(avecParametres(ARTICLES_EQUIPE, { etat }));
export const chargerArticleEquipe = (id: string) =>
  requeteApi<ArticleEquipe>(`${ARTICLES_EQUIPE}/${id}`);
export const publierArticleEquipe = (id: string, version: number) =>
  envoyerJson<ArticleEquipe>(`${ARTICLES_EQUIPE}/${id}/publier`, { version });
export const retirerArticleEquipe = (id: string, version: number, motif: string) =>
  envoyerJson<ArticleEquipe>(`${ARTICLES_EQUIPE}/${id}/retirer`, { version, motif });
export const choisirUne = (adresse: string) =>
  envoyerJson<void>(`${ARTICLES_EQUIPE}/une`, { adresse }, "PUT");
export const retirerUne = () => envoyerJson<void>(`${ARTICLES_EQUIPE}/une`, undefined, "DELETE");
export const chargerArticle = (adresse: string) =>
  requeteApi<ArticlePublic>(`/api/articles/${encodeURIComponent(adresse)}`);

// Espace du président (spec 026) : « Mon club » et propositions de fiche.
export const chargerEspaceClub = (clubId: string) =>
  requeteApi<EspaceClub>(`/api/clubs/${clubId}/espace`);
export const proposerFiche = (entree: { description: string | null; axes: string[] }) =>
  envoyerJson<PropositionFiche>("/api/clubs/moi/fiche", entree);
export const retirerProposition = (id: string) =>
  envoyerJson<void>(`/api/clubs/moi/fiche/${id}`, undefined, "DELETE");

// Commentaires (spec 025) : en attente jusqu'à leur approbation, puis lisibles sous l'article.
const commentairesDe = (adresse: string) =>
  `/api/articles/${encodeURIComponent(adresse)}/commentaires`;
export const chargerCommentaires = (adresse: string, page = 1) =>
  requeteApi<CommentairesPublics>(avecParametres(commentairesDe(adresse), { page }));
export const commenterArticle = (adresse: string, texte: string, afficherClub = true) =>
  envoyerJson<CommentaireAuteur>(commentairesDe(adresse), { texte, afficher_club: afficherClub });
export const chargerMesCommentaires = (article?: string) =>
  requeteApi<MesCommentaires>(avecParametres("/api/mes-commentaires", { article }));
export const retirerCommentaire = (id: string) =>
  envoyerJson<void>(`/api/mes-commentaires/${id}`, undefined, "DELETE");
// Retrait par l'équipe, avec le droit « Modération : Supprimer » (spec 062).
export const retirerCommentaireEquipe = (id: string, motif: string) =>
  envoyerJson<void>(`/api/admin/commentaires/${id}/retirer`, { motif });

// Partages d'articles (specs 044 et 078) -----------------------------------------------------------------------

export type ReseauPartage = Schemas["ReseauPartage"];
export type PartageAuteur = Schemas["PartageAuteur"];
export type MesPartages = Schemas["MesPartages"];
export type EtatPartagesArticle = Schemas["EtatPartagesArticle"];

export const declarerPartage = (adresse: string, reseau: ReseauPartage, lien: string) =>
  envoyerJson<PartageAuteur>(`/api/articles/${encodeURIComponent(adresse)}/partages`, {
    reseau,
    lien,
  });
export const chargerEtatPartages = (adresse: string) =>
  requeteApi<EtatPartagesArticle>(`/api/articles/${encodeURIComponent(adresse)}/partages/moi`);
export const chargerMesPartages = () => requeteApi<MesPartages>("/api/partages/moi");

export type VueCarteClassement = "national" | "dre" | "club";
export type OptionsCarteClassement = {
  niveau: VueCarteClassement;
  periode: PeriodeClassement;
  club: boolean;
};
// La carte « Partager mon classement » : une image PNG produite par l'API pour la personne connectée.
export async function chargerCarteClassement(options: OptionsCarteClassement): Promise<Blob> {
  let reponse: Response;
  try {
    reponse = await envoyer(
      avecParametres("/api/classements/moi/carte.png", {
        niveau: options.niveau,
        periode: options.periode,
        club: options.club ? 1 : 0,
      }),
      {},
    );
  } catch {
    throw new ErreurApi(0, MESSAGE_INDISPONIBLE);
  }
  if (!reponse.ok) {
    const corps = (await reponse.json().catch(() => null)) as { detail?: unknown } | null;
    throw new ErreurApi(
      reponse.status,
      typeof corps?.detail === "string" ? corps.detail : MESSAGE_INDISPONIBLE,
    );
  }
  return reponse.blob();
}

const MODERATION = "/api/admin/moderation";
export const chargerFileModeration = (filtres: Record<string, string | number | undefined> = {}) =>
  requeteApi<FileModeration>(avecParametres(MODERATION, filtres));
export const chargerApercuModeration = (id: string) =>
  requeteApi<ApercuModeration>(`${MODERATION}/${id}`);
export const deciderModeration = (
  id: string,
  decision: "approuver" | "corriger" | "refuser" | "depublier" | "republier" | "renvoyer",
  version: number,
  motif?: string,
  doublonDe?: string,
) =>
  envoyerJson<ApercuModeration>(
    `${MODERATION}/${id}/${decision}`,
    decision === "approuver"
      ? { version, ...(doublonDe ? { doublon_de: doublonDe } : {}) }
      : decision === "republier"
        ? { version }
        : { version, motif },
  );
// Spec 074 : le brouillon de l'équipe sur un article ou une actualité retirés du site.
export const modifierBrouillonEquipe = (id: string, champs: ChampsArticle, version: number) =>
  envoyerJson<ApercuModeration>(`${MODERATION}/${id}/brouillon`, { ...champs, version }, "PUT");
export const abandonnerBrouillonEquipe = (id: string, version: number) =>
  envoyerJson<ApercuModeration>(
    `${MODERATION}/${id}/brouillon?version=${version}`,
    undefined,
    "DELETE",
  );

// Centre de notifications (spec 023).
export const chargerNotifications = () => requeteApi<Notifications>("/api/notifications");
export const compterNotifications = () =>
  requeteApi<{ non_lues: number }>("/api/notifications/compte");
export const marquerNotificationLue = (id: string) =>
  envoyerJson<void>(`/api/notifications/${id}/lue`);
export const marquerToutesLues = () => envoyerJson<void>("/api/notifications/lues");

// Photos des articles (spec 024). L'envoi passe par XMLHttpRequest pour suivre la progression sur un réseau lent.
export type TaillePhoto = "grande" | "vignette";
export const urlPhotoAuteur = (
  articleId: string,
  photoId: string,
  taille: TaillePhoto,
  nature: Nature = "article",
) => `${REDACTION[nature]}/${articleId}/photos/${photoId}/${taille}`;
export const urlPhotoPublique = (adresse: string, photoId: string, taille: TaillePhoto) =>
  `/api/articles/${encodeURIComponent(adresse)}/photos/${photoId}/${taille}`;
export const urlPhotoModeration = (contenuId: string, photoId: string, taille: TaillePhoto) =>
  `${MODERATION}/${contenuId}/photos/${photoId}/${taille}`;

// L'envoi d'un formulaire de photo, avec sa progression ; la réponse de l'API est rendue telle quelle.
function envoyerFormulairePhoto<T>(
  url: string,
  donnees: FormData,
  progression: (fraction: number) => void,
  methode = "POST",
): Promise<T> {
  return new Promise((resoudre, rejeter) => {
    const requete = new XMLHttpRequest();
    requete.open(methode, url);
    requete.timeout = 120_000;
    requete.upload.onprogress = (e) => e.lengthComputable && progression(e.loaded / e.total);
    requete.onload = () => {
      let corps: unknown = null;
      try {
        corps = JSON.parse(requete.responseText);
      } catch {
        corps = null;
      }
      if (requete.status >= 200 && requete.status < 300) return resoudre(corps as T);
      // Au-delà de 20 Mo, le proxy répond lui-même, sans message de l'API.
      if (requete.status === 413)
        return rejeter(
          new ErreurApi(413, "Cette photo est trop lourde : choisis une photo de 8 Mo au plus."),
        );
      const detail = (corps as { detail?: unknown } | null)?.detail;
      rejeter(new ErreurApi(requete.status, typeof detail === "string" ? detail : MESSAGE_SAISIE));
    };
    requete.onerror = requete.ontimeout = () => rejeter(new ErreurApi(0, MESSAGE_INDISPONIBLE));
    requete.send(donnees);
  });
}

export type EnvoiPhoto = { fichier: File; version: number; legende: string; couverture: boolean };

function formulairePhoto(entree: EnvoiPhoto, avecCouverture = true): FormData {
  const donnees = new FormData();
  donnees.append("fichier", entree.fichier);
  donnees.append("version", String(entree.version));
  donnees.append("attestation", "true");
  if (entree.legende.trim()) donnees.append("legende", entree.legende.trim());
  if (avecCouverture) donnees.append("couverture", entree.couverture ? "true" : "false");
  return donnees;
}

export const envoyerPhoto = (
  articleId: string,
  entree: EnvoiPhoto,
  progression: (fraction: number) => void,
  nature: Nature = "article",
) =>
  envoyerFormulairePhoto<ArticleAuteur>(
    `${REDACTION[nature]}/${articleId}/photos`,
    formulairePhoto(entree),
    progression,
  );
export const modifierPhoto = (
  articleId: string,
  photoId: string,
  entree: { version: number; legende?: string | null; couverture?: boolean; ordre?: number },
  nature: Nature = "article",
) =>
  envoyerJson<ArticleAuteur>(
    `${REDACTION[nature]}/${articleId}/photos/${photoId}`,
    entree,
    "PATCH",
  );
export const retirerPhoto = (
  articleId: string,
  photoId: string,
  version: number,
  nature: Nature = "article",
) =>
  envoyerJson<ArticleAuteur>(
    `${REDACTION[nature]}/${articleId}/photos/${photoId}?version=${version}`,
    undefined,
    "DELETE",
  );

// Photos d'un article gérées par l'équipe depuis la modération (spec 067) : chaque opération renvoie l'aperçu.
export const equipeAjouterPhoto = (
  contenuId: string,
  entree: EnvoiPhoto,
  progression: (fraction: number) => void,
) =>
  envoyerFormulairePhoto<ApercuModeration>(
    `${MODERATION}/${contenuId}/photos`,
    formulairePhoto(entree),
    progression,
  );
export const equipeRemplacerPhoto = (
  contenuId: string,
  photoId: string,
  entree: EnvoiPhoto,
  progression: (fraction: number) => void,
) =>
  envoyerFormulairePhoto<ApercuModeration>(
    `${MODERATION}/${contenuId}/photos/${photoId}/remplacer`,
    formulairePhoto(entree, false),
    progression,
  );
export const equipeModifierPhoto = (
  contenuId: string,
  photoId: string,
  entree: { version: number; legende?: string | null; couverture?: boolean; ordre?: number },
) => envoyerJson<ApercuModeration>(`${MODERATION}/${contenuId}/photos/${photoId}`, entree, "PATCH");
export const equipeRetirerPhoto = (contenuId: string, photoId: string, version: number) =>
  envoyerJson<ApercuModeration>(
    `${MODERATION}/${contenuId}/photos/${photoId}?version=${version}`,
    undefined,
    "DELETE",
  );

// Quiz (spec 027) ----------------------------------------------------------------------------------------
// Le serveur arbitre la partie : il envoie une question à la fois, sans sa réponse, et calcule seul le score.

// Les appels d'une partie : ceux du joueur, ou ceux du mode test de l'espace admin.
export type AppelsPartie = {
  reprendre: (tentativeId: string) => Promise<EtatPartie>;
  repondre: (tentativeId: string, rang: number, choix: number) => Promise<EtatPartie>;
};

export const chargerQuiz = (axe?: string) =>
  requeteApi<ListeQuiz>(avecParametres("/api/quiz", { axe }));
export const lancerQuiz = (quizId: string) =>
  envoyerJson<EtatPartie>(`/api/quiz/${quizId}/tentatives`);
// Quiz ouverts depuis la page des jeux (spec 031) : un joueur sans compte joue trois quiz au plus.
export type CatalogueQuiz = Schemas["CatalogueQuiz"];
export type QuizOuvert = Schemas["QuizOuvert"];
export const chargerCatalogueJeux = () => requeteApi<CatalogueQuiz>("/api/jeux/quiz");
// Spec 034 : la progression de l'élève dans les quiz Jeux (étoiles, sous-totaux, carte Gold).
export type ProgressionJeux = Schemas["ProgressionJeux"];
export const chargerProgressionJeux = () =>
  requeteApi<ProgressionJeux>("/api/jeux/quiz/progression");
// Spec 034, lot 4 : le tableau de bord annuel de l'élève, le total de son club, les années académiques.
export type TableauGamification = Schemas["TableauGamification"];
export const chargerMaGamification = () =>
  requeteApi<TableauGamification>("/api/eleves/moi/gamification");
export type PointsDuClub = Schemas["PointsDuClub"];
export const chargerPointsDuClub = () => requeteApi<PointsDuClub>("/api/points/mon-club");
export type AnneeAdmin = Schemas["AnneeAdmin"];
export type AnneeCreation = Schemas["AnneeCreation"];
export const adminListerAnnees = () => requeteApi<AnneeAdmin[]>("/api/admin/points/annees");
export const adminCreerAnnee = (entree: AnneeCreation) =>
  envoyerJson<AnneeAdmin>("/api/admin/points/annees", entree);
export const adminCloturerAnnee = (id: string) =>
  envoyerJson<AnneeAdmin>(`/api/admin/points/annees/${id}/cloture`);
export const adminPasserAncienEleve = (id: string) =>
  envoyerJson<null>(`/api/admin/points/anciens-eleves/${id}`);
export const lancerQuizOuvert = (quizId: string) =>
  envoyerJson<EtatPartie>(`/api/jeux/quiz/${quizId}/tentatives`);
export const partieSansCompte: AppelsPartie = {
  reprendre: (id) => requeteApi<EtatPartie>(`/api/jeux/quiz/tentatives/${id}`),
  repondre: (id, rang, choix) =>
    envoyerJson<EtatPartie>(`/api/jeux/quiz/tentatives/${id}/reponses`, { rang, choix }),
};
export const partieJoueur: AppelsPartie = {
  reprendre: (id) => requeteApi<EtatPartie>(`/api/quiz/tentatives/${id}`),
  repondre: (id, rang, choix) =>
    envoyerJson<EtatPartie>(`/api/quiz/tentatives/${id}/reponses`, { rang, choix }),
};

const BANQUE = "/api/admin/quiz";
export const chargerBanque = (filtres: { etat?: EtatQuiz; parcours?: Parcours } = {}) =>
  requeteApi<ListeBanque>(avecParametres(BANQUE, filtres));
export const chargerQuizBanque = (id: string) => requeteApi<QuizDetail>(`${BANQUE}/${id}`);
export const creerQuiz = (entree: QuizEntree) => envoyerJson<QuizDetail>(BANQUE, entree);
export const modifierQuiz = (id: string, entree: QuizEntree) =>
  envoyerJson<QuizDetail>(`${BANQUE}/${id}`, entree, "PUT");
export const ajouterQuestion = (id: string, entree: QuestionEntree) =>
  envoyerJson<QuizDetail>(`${BANQUE}/${id}/questions`, entree);
export const modifierQuestion = (id: string, questionId: string, entree: QuestionEntree) =>
  envoyerJson<QuizDetail>(`${BANQUE}/${id}/questions/${questionId}`, entree, "PUT");
export const retirerQuestion = (id: string, questionId: string) =>
  envoyerJson<QuizDetail>(`${BANQUE}/${id}/questions/${questionId}`, undefined, "DELETE");
export const soumettreQuiz = (id: string) => envoyerJson<QuizDetail>(`${BANQUE}/${id}/soumettre`);
export const reprendreQuiz = (id: string) => envoyerJson<QuizDetail>(`${BANQUE}/${id}/reprendre`);
export const approuverQuiz = (
  id: string,
  entree: { validateur_nom: string; validateur_qualite: string },
) => envoyerJson<QuizDetail>(`${BANQUE}/${id}/approuver`, entree);
export const refuserQuiz = (id: string, motif: string) =>
  envoyerJson<QuizDetail>(`${BANQUE}/${id}/refuser`, { motif });
export const depublierQuiz = (id: string, motif: string) =>
  envoyerJson<QuizDetail>(`${BANQUE}/${id}/depublier`, { motif });
export const lancerEssai = (id: string) => envoyerJson<EtatPartie>(`${BANQUE}/${id}/essais`);
export const partieEssai: AppelsPartie = {
  reprendre: (id) => requeteApi<EtatPartie>(`${BANQUE}/essais/${id}`),
  repondre: (id, rang, choix) =>
    envoyerJson<EtatPartie>(`${BANQUE}/essais/${id}/reponses`, { rang, choix }),
};
export const chargerParametresQuiz = (parcours: Parcours = "jeux") =>
  requeteApi<HistoriqueParametres>(`${BANQUE}/parametres?parcours=${parcours}`);
export const changerParametresQuiz = (entree: ParametresEntree, parcours: Parcours = "jeux") =>
  envoyerJson<ParametresSortie>(`${BANQUE}/parametres?parcours=${parcours}`, entree, "PUT");

// Certification Génie Imhotep (spec 029) ------------------------------------------------------------------
// Les parties du parcours passent par les routes des quiz ; le PDF du certificat n'est servi qu'à son titulaire.

export const chargerMaCertification = () => requeteApi<MaCertification>("/api/certification");
// Ce que garde un joueur qui n'a plus accès au parcours (spec 053).
export type AcquisCertification = components["schemas"]["AcquisCertification"];
export const chargerAcquisCertification = () =>
  requeteApi<AcquisCertification>("/api/certification/acquis");
export const URL_CERTIFICAT_PDF = "/api/certification/certificat.pdf";
// RULES : le club de l'élève n'apparaît à la vérification publique que s'il le souhaite.
export const choisirClubCertificat = (afficher: boolean) =>
  envoyerJson<MaCertification["certificat"]>("/api/certification/club", { afficher }, "PUT");
export const verifierCertificat = (numero: string) =>
  requeteApi<VerificationCertificat>(`/api/certificats/${encodeURIComponent(numero)}`);

// Cartes numériques (spec 040) ------------------------------------------------------------------------------
// Les fichiers ne sont servis qu'au titulaire ; la vérification publique n'accepte que le code secret du QR.

export const chargerMaCarte = () => requeteApi<MaCarte>("/api/cartes/moi");
export const URL_CARTE_PDF = "/api/cartes/moi.pdf";
export const URL_CARTE_PNG = "/api/cartes/moi.png";
export const verifierCarte = (code: string) =>
  requeteApi<VerificationCarte>(`/api/cartes/verification/${encodeURIComponent(code)}`);
export const suspendreCarte = (utilisateurId: string, motif: string) =>
  envoyerJson<CarteAdmin>(`/api/admin/inscrits/${utilisateurId}/carte/suspendre`, { motif });
export const reactiverCarte = (utilisateurId: string, motif: string) =>
  envoyerJson<CarteAdmin>(`/api/admin/inscrits/${utilisateurId}/carte/reactiver`, { motif });

const GESTION_CERTIFICATION = "/api/admin/certification";
export const chargerReglesBadges = () =>
  requeteApi<HistoriqueRegles>(`${GESTION_CERTIFICATION}/regles`);
export const changerReglesBadges = (entree: ReglesEntree) =>
  envoyerJson<ReglesSortie>(`${GESTION_CERTIFICATION}/regles`, entree, "PUT");
export const chargerCertificats = (etat?: EtatCertificat) =>
  requeteApi<ListeCertificats>(avecParametres(`${GESTION_CERTIFICATION}/certificats`, { etat }));
export const chargerBadgesDelivres = () =>
  requeteApi<ListeBadges>(`${GESTION_CERTIFICATION}/badges`);
export const revoquerCertificat = (id: string, motif: string) =>
  envoyerJson<CertificatGestion>(`${GESTION_CERTIFICATION}/certificats/${id}/revoquer`, { motif });
export const reemettreCertificat = (id: string) =>
  envoyerJson<CertificatGestion>(`${GESTION_CERTIFICATION}/certificats/${id}/reemettre`);
// Suivi des certifications (spec 043) : candidats, chiffres et export nominatif (national, motivé).
export type FiltresCandidatsSuivi = {
  [Cle in keyof FiltresCandidats]?: NonNullable<FiltresCandidats[Cle]> | undefined;
};
export const chargerCandidatsCertification = (
  filtres: FiltresCandidatsSuivi & { page?: number | undefined; par_page?: number | undefined },
) => requeteApi<PageCandidats>(avecParametres(`${GESTION_CERTIFICATION}/suivi/candidats`, filtres));
export const chargerStatistiquesCertification = () =>
  requeteApi<StatistiquesCertification>(`${GESTION_CERTIFICATION}/suivi/statistiques`);
export async function exporterCandidatsCertification(
  filtres: FiltresCandidatsSuivi,
  finalite: string,
): Promise<Blob> {
  let reponse: Response;
  try {
    reponse = await envoyer(`${GESTION_CERTIFICATION}/suivi/candidats/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filtres, finalite }),
    });
  } catch {
    throw new ErreurApi(0, MESSAGE_INDISPONIBLE);
  }
  if (!reponse.ok) {
    const corps = (await reponse.json().catch(() => null)) as { detail?: unknown } | null;
    const detail = typeof corps?.detail === "string" ? corps.detail : null;
    throw new ErreurApi(
      reponse.status,
      detail ?? (reponse.status === 422 ? MESSAGE_SAISIE : MESSAGE_INDISPONIBLE),
    );
  }
  return reponse.blob();
}

// Bibliothèque (spec 028) --------------------------------------------------------------------------------
// Publique : liste, PDF (lire ou télécharger) et couvertures, sans connexion. Gestion : espace admin.

export const chargerBibliotheque = (filtres: { categorie?: CategorieRessource; axe?: string }) =>
  requeteApi<BibliothequePublique>(avecParametres("/api/bibliotheque", filtres));
export const urlRessource = (id: string, telecharger = false) =>
  `/api/bibliotheque/${id}/fichier${telecharger ? "?telecharger=1" : ""}`;

const GESTION_BIBLIOTHEQUE = "/api/admin/bibliotheque";
export const chargerRessources = (etat?: EtatRessource) =>
  requeteApi<ListeGestion>(avecParametres(GESTION_BIBLIOTHEQUE, { etat }));
export const chargerRessource = (id: string) =>
  requeteApi<RessourceGestion>(`${GESTION_BIBLIOTHEQUE}/${id}`);
export const creerRessource = (entree: RessourceEntree) =>
  envoyerJson<RessourceGestion>(GESTION_BIBLIOTHEQUE, entree);
export const modifierRessource = (id: string, entree: RessourceEntree) =>
  envoyerJson<RessourceGestion>(`${GESTION_BIBLIOTHEQUE}/${id}`, entree, "PUT");
export const supprimerRessource = (id: string) =>
  envoyerJson<void>(`${GESTION_BIBLIOTHEQUE}/${id}`, undefined, "DELETE");
export const retirerCouvertureRessource = (id: string) =>
  envoyerJson<RessourceGestion>(`${GESTION_BIBLIOTHEQUE}/${id}/couverture`, undefined, "DELETE");
export const reprendreRessource = (id: string) =>
  envoyerJson<RessourceGestion>(`${GESTION_BIBLIOTHEQUE}/${id}/reprendre`);
// Spec 073 : depuis un brouillon, par qui a le droit « approuver » ; la ressource part en ligne aussitôt.
export const publierRessource = (id: string) =>
  envoyerJson<RessourceGestion>(`${GESTION_BIBLIOTHEQUE}/${id}/publier`);
export const depublierRessource = (id: string, motif: string) =>
  envoyerJson<RessourceGestion>(`${GESTION_BIBLIOTHEQUE}/${id}/depublier`, { motif });
// Relecture par l'équipe, quel que soit l'état ; `v` change avec le fichier, pour ne pas revoir l'ancien.
export const urlRelectureRessource = (id: string, version: string) =>
  `${GESTION_BIBLIOTHEQUE}/${id}/fichier?v=${encodeURIComponent(version)}`;
export const urlCouvertureGestion = (id: string, version: string) =>
  `${GESTION_BIBLIOTHEQUE}/${id}/couverture/vignette?v=${encodeURIComponent(version)}`;

export type FichierRessource = "fichier" | "couverture";

// Envoi avec progression (un PDF peut peser 20 Mo sur une connexion lente).
export function deposerFichierRessource(
  id: string,
  quoi: FichierRessource,
  fichier: File,
  progression: (fraction: number) => void,
): Promise<RessourceGestion> {
  const donnees = new FormData();
  donnees.append("fichier", fichier);
  return new Promise((resoudre, rejeter) => {
    const requete = new XMLHttpRequest();
    requete.open("PUT", `${GESTION_BIBLIOTHEQUE}/${id}/${quoi}`);
    requete.timeout = 300_000;
    requete.upload.onprogress = (e) => e.lengthComputable && progression(e.loaded / e.total);
    requete.onload = () => {
      let corps: unknown = null;
      try {
        corps = JSON.parse(requete.responseText);
      } catch {
        corps = null;
      }
      if (requete.status >= 200 && requete.status < 300) return resoudre(corps as RessourceGestion);
      const detail = (corps as { detail?: unknown } | null)?.detail;
      // Au-delà de la limite du proxy, il répond lui-même, sans message de l'API.
      if (requete.status === 413 && typeof detail !== "string")
        return rejeter(
          new ErreurApi(
            413,
            quoi === "fichier"
              ? "Ce PDF est trop lourd : 20 Mo au plus."
              : "Cette image est trop lourde : 8 Mo au plus.",
          ),
        );
      rejeter(new ErreurApi(requete.status, typeof detail === "string" ? detail : MESSAGE_SAISIE));
    };
    requete.onerror = requete.ontimeout = () => rejeter(new ErreurApi(0, MESSAGE_INDISPONIBLE));
    requete.send(donnees);
  });
}

// Rapports d'activité, mensuels et bilans (spec 038) : privés, lus par l'auteur, les encadreurs du club et le
// président (rapport d'activité). Les justificatifs se téléchargent en pièce jointe.
export type ModeleRapport = Schemas["ModeleRapport"];
export type RapportResume = Schemas["RapportResume"];
export type RapportDetail = Schemas["RapportDetail"];
export type MesRapports = Schemas["MesRapports"];
export type RapportsDunAxe = Schemas["RapportsDunAxe"];
export type CarteAxe = Schemas["CarteAxe"];
export type TypeActivite = Schemas["TypeActivite"];
export type RapportModeration = Schemas["RapportModeration"];
export type TypeActiviteAdmin = Schemas["TypeActiviteAdmin"];
export type TypeActiviteCreation = Schemas["TypeActiviteCreation"];
export type TypeActiviteModification = Schemas["TypeActiviteModification"];
export type SortePiece = "documents" | "photos";

const RAPPORTS = "/api/rapports";
export const chargerMesRapports = () => requeteApi<MesRapports>(RAPPORTS);
export const chargerRapport = (id: string) => requeteApi<RapportDetail>(`${RAPPORTS}/${id}`);
export const chargerTypesActivite = () => requeteApi<TypeActivite[]>(`${RAPPORTS}/types-activite`);
export const creerRapport = (modele: ModeleRapport, axeCode?: string) =>
  envoyerJson<RapportDetail>(RAPPORTS, { modele, ...(axeCode ? { axe_code: axeCode } : {}) });
// Spec 056 : les rapports d'activité d'un axe.
export const chargerRapportsDunAxe = (code: string) =>
  requeteApi<RapportsDunAxe>(`${RAPPORTS}/axes/${encodeURIComponent(code)}`);
export const modifierRapport = (id: string, version: number, donnees: Record<string, unknown>) =>
  envoyerJson<RapportDetail>(`${RAPPORTS}/${id}`, { version, donnees }, "PUT");
export const soumettreRapport = (id: string, version: number) =>
  envoyerJson<RapportDetail>(`${RAPPORTS}/${id}/soumission`, { version });
export const supprimerRapport = (id: string) =>
  envoyerJson<void>(`${RAPPORTS}/${id}`, undefined, "DELETE");
export const retirerPieceRapport = (
  id: string,
  sorte: SortePiece,
  pieceId: string,
  version: number,
) =>
  envoyerJson<RapportDetail>(
    avecParametres(`${RAPPORTS}/${id}/${sorte}/${pieceId}`, { version }),
    undefined,
    "DELETE",
  );
export const urlDocumentRapport = (id: string, pieceId: string) =>
  `${RAPPORTS}/${id}/documents/${pieceId}`;
export const urlPhotoRapport = (id: string, photoId: string, taille: TaillePhoto) =>
  `${RAPPORTS}/${id}/photos/${photoId}/${taille}`;
export const urlDocumentModeration = (id: string, pieceId: string) =>
  `/api/admin/rapports/${id}/documents/${pieceId}`;

export async function envoyerPieceRapport(
  id: string,
  sorte: SortePiece,
  entree: { fichier: File; version: number; legende?: string },
): Promise<RapportDetail> {
  const donnees = new FormData();
  donnees.append("fichier", entree.fichier);
  donnees.append("version", String(entree.version));
  // L'attestation est cochée dans le formulaire avant que l'envoi d'une photo soit possible.
  if (sorte === "photos") donnees.append("attestation", "true");
  if (entree.legende?.trim()) donnees.append("legende", entree.legende.trim());
  return requeteApi<RapportDetail>(`${RAPPORTS}/${id}/${sorte}`, { method: "POST", body: donnees });
}

export const adminListerTypesActivite = () =>
  requeteApi<TypeActiviteAdmin[]>(`${REFERENTIEL}/types-activite`);
export const adminCreerTypeActivite = (entree: TypeActiviteCreation) =>
  envoyerJson<TypeActiviteAdmin>(`${REFERENTIEL}/types-activite`, entree);
export const adminModifierTypeActivite = (code: string, entree: TypeActiviteModification) =>
  envoyerJson<TypeActiviteAdmin>(`${REFERENTIEL}/types-activite/${code}`, entree, "PATCH");
export type SemestreRapport = Schemas["SemestreRapport"];
export const chargerSemestresRapport = () => requeteApi<SemestreRapport[]>(`${RAPPORTS}/semestres`);
export type PageArchive = Schemas["PageArchive"];
export type FiltresArchive = {
  modele?: ModeleRapport | undefined;
  etat?: "soumis" | "a_corriger" | "approuve" | "refuse" | undefined;
  dre?: string | undefined;
  recherche?: string | undefined;
  axe?: string | undefined;
  du?: string | undefined;
  au?: string | undefined;
  page?: number | undefined;
};
export const adminArchiveRapports = (filtres: FiltresArchive) =>
  requeteApi<PageArchive>(avecParametres("/api/admin/rapports", filtres));
export const urlExportRapports = (filtres: FiltresArchive) =>
  avecParametres("/api/admin/rapports/export.csv", { ...filtres, page: undefined });
export const urlPdfRapport = (id: string) => `${RAPPORTS}/${id}/export.pdf`;
export const urlPdfRapportAdmin = (id: string) => `/api/admin/rapports/${id}/export.pdf`;

// Réinitialisation du mot de passe (spec 039) : un membre confirmé par l'encadreur de son club ; « mot de passe
// oublié » par e-mail pour les encadreurs et les visiteurs.
export const reinitialiserMembre = (affiliationId: string, motif: string) =>
  envoyerJson<{ mot_de_passe: string }>(
    `/api/clubs/mon-club-sante/affiliations/${affiliationId}/mot-de-passe`,
    { motif },
  );
export const demanderLienMotDePasse = (email: string) =>
  envoyerJson<{ message: string }>("/api/comptes/mot-de-passe-oublie", { email });
// Le jeton voyage dans le corps de la requête : dans l'adresse, il finirait dans les journaux d'accès.
export const verifierLienMotDePasse = (jeton: string) =>
  envoyerJson<{ valide: boolean }>("/api/comptes/mot-de-passe-oublie/verification", { jeton });
export const choisirMotDePasse = (jeton: string, nouveau: string) =>
  envoyerJson<void>("/api/comptes/mot-de-passe-oublie/choix", { jeton, nouveau });

// Spec 041 : l'agenda public, l'agenda du club et les réponses des membres.
export type EvenementPublic = Schemas["EvenementPublic"];
export type PageAgenda = Schemas["PageAgenda"];
export type EvenementDuClub = Schemas["EvenementDuClub"];
export type AgendaDuClub = Schemas["AgendaDuClub"];
export type ReponsesEvenement = Schemas["ReponsesEvenement"];
export type ChampsEvenement = Schemas["ChampsEvenement"];
export type ReponseAgenda = "participe" | "peut_etre" | "non";
export type FiltresAgenda = {
  periode?: "a_venir" | "passe" | undefined;
  dre?: string | undefined;
  club?: string | undefined;
  type?: string | undefined;
  axe?: string | undefined;
  niveau?: "national" | "regional" | "club" | undefined;
};

export const chargerAgenda = (filtres: FiltresAgenda = {}) =>
  requeteApi<PageAgenda>(avecParametres("/api/agenda", filtres));
export const chargerProchainsEvenements = () =>
  requeteApi<EvenementPublic[]>("/api/agenda/prochains");
export const chargerEvenement = (id: string) =>
  requeteApi<EvenementPublic>(`/api/agenda/${encodeURIComponent(id)}`);
export const chargerMesEvenements = () =>
  requeteApi<EvenementPublic[]>("/api/agenda/mes-evenements");
export const repondreEvenement = (id: string, reponse: ReponseAgenda) =>
  envoyerJson<EvenementPublic>(`/api/agenda/${id}/reponse`, { reponse }, "PUT");

export const chargerAgendaDuClub = () => requeteApi<AgendaDuClub>("/api/clubs/moi/agenda");
export const chargerEvenementDuClub = (id: string) =>
  requeteApi<EvenementDuClub>(`/api/clubs/moi/agenda/${id}`);
export const creerEvenement = (champs: Record<string, unknown>) =>
  envoyerJson<EvenementDuClub>("/api/clubs/moi/agenda", champs);
export const modifierEvenement = (id: string, version: number, champs: Record<string, unknown>) =>
  envoyerJson<EvenementDuClub>(`/api/clubs/moi/agenda/${id}`, { version, champs }, "PUT");
export const soumettreEvenement = (id: string, version: number) =>
  envoyerJson<EvenementDuClub>(`/api/clubs/moi/agenda/${id}/soumettre`, { version });
export const retirerEvenement = (id: string, version: number) =>
  envoyerJson<EvenementDuClub>(`/api/clubs/moi/agenda/${id}/retirer`, { version });
export const supprimerEvenement = (id: string, version: number) =>
  requeteApi<void>(`/api/clubs/moi/agenda/${id}?version=${version}`, { method: "DELETE" });
export const annulerEvenement = (id: string, motif: string) =>
  envoyerJson<EvenementDuClub>(`/api/clubs/moi/agenda/${id}/annuler`, { motif });
export const chargerReponsesEvenement = (id: string) =>
  requeteApi<ReponsesEvenement>(`/api/clubs/moi/agenda/${id}/reponses`);
export const pointerPresences = (id: string, presences: Record<string, boolean>) =>
  envoyerJson<ReponsesEvenement>(`/api/clubs/moi/agenda/${id}/presences`, { presences }, "PUT");

export const adminChargerAgenda = (periode: "a_venir" | "passe" = "a_venir") =>
  requeteApi<EvenementPublic[]>(avecParametres("/api/admin/agenda", { periode }));
export const adminCreerEvenement = (corps: {
  niveau: "national" | "regional";
  dre_code: string | null;
  champs: Record<string, unknown>;
}) => envoyerJson<EvenementPublic>("/api/admin/agenda", corps);
export const adminModifierEvenement = (
  id: string,
  corps: {
    niveau: "national" | "regional";
    dre_code: string | null;
    champs: Record<string, unknown>;
  },
) => envoyerJson<EvenementPublic>(`/api/admin/agenda/${id}`, corps, "PUT");
export const adminAnnulerEvenement = (id: string, motif: string) =>
  envoyerJson<EvenementPublic>(`/api/admin/agenda/${id}/annuler`, { motif });

// Spec 058 : les forums. Publics (lus par tous), privés (le club seul), animés par les encadreurs du club.
export type ForumResume = Schemas["ForumResume"];
export type ForumDetail = Schemas["ForumDetail"];
export type ForumAnime = Schemas["ForumAnime"];
export type PageForums = Schemas["PageForums"];
export type MesForums = Schemas["MesForums"];
export type MessageForum = Schemas["MessageForum"];
export type PageMessages = Schemas["PageMessages"];
export type MessagePublicAuteur = Schemas["MessagePublicAuteur"];
export type AnimationForum = Schemas["AnimationForum"];
export type ForumAdmin = Schemas["ForumAdmin"];
export type ForumAdminDetail = Schemas["ForumAdminDetail"];
export type PageForumsAdmin = Schemas["PageForumsAdmin"];
export type PageMessagesAdmin = Schemas["PageMessagesAdmin"];
export type SignalementForum = Schemas["SignalementForumAdmin"];
export type VisibiliteForum = Schemas["VisibiliteForum"];
export type SujetForum = { titre: string; axe_code: string; presentation: string };

// Les mêmes routes pour un public et un privé, sous deux adresses : l'API décide de qui lit et écrit.
const racineForum = (v: VisibiliteForum) =>
  v === "prive" ? "/api/clubs/moi/forums" : "/api/forums";
export const chargerForums = (axe?: string, page = 1) =>
  requeteApi<PageForums>(avecParametres("/api/forums", { axe, page }));
export const chargerForumsDuClub = (page = 1) =>
  requeteApi<PageForums>(avecParametres("/api/clubs/moi/forums", { page }));
export const chargerForum = (v: VisibiliteForum, id: string) =>
  requeteApi<ForumDetail>(`${racineForum(v)}/${encodeURIComponent(id)}`);
export const chargerMessagesForum = (v: VisibiliteForum, id: string, page: number) =>
  requeteApi<PageMessages>(avecParametres(`${racineForum(v)}/${id}/messages`, { page }));
export const ecrireDansForum = (
  v: VisibiliteForum,
  id: string,
  corps: { texte: string; reponse_a: string | null; afficher_club: boolean },
) => envoyerJson<unknown>(`${racineForum(v)}/${id}/messages`, corps);
export const retirerMonMessage = (v: VisibiliteForum, messageId: string) =>
  requeteApi<void>(`${racineForum(v)}/messages/${messageId}`, { method: "DELETE" });
export const signalerMessage = (v: VisibiliteForum, messageId: string, motif: string) =>
  envoyerJson<void>(`${racineForum(v)}/messages/${messageId}/signalement`, { motif });
export const chargerMesMessagesForum = (id: string) =>
  requeteApi<MessagePublicAuteur[]>(`/api/forums/${id}/mes-messages`);

export const chargerMesForums = () => requeteApi<MesForums>("/api/mes-forums");
export const chargerForumAnime = (id: string) =>
  requeteApi<ForumAnime>(`/api/mes-forums/${encodeURIComponent(id)}`);
export const creerForum = (corps: SujetForum & { visibilite: VisibiliteForum }) =>
  envoyerJson<ForumAnime>("/api/mes-forums", corps);
export const modifierForum = (id: string, version: number, sujet: SujetForum) =>
  envoyerJson<ForumAnime>(`/api/mes-forums/${id}`, { ...sujet, version }, "PUT");
export const soumettreForum = (id: string, version: number) =>
  envoyerJson<ForumAnime>(`/api/mes-forums/${id}/soumettre`, { version });
export const reprendreForum = (id: string, version: number) =>
  envoyerJson<ForumAnime>(`/api/mes-forums/${id}/reprendre`, { version });
export const supprimerForum = (id: string, version: number) =>
  requeteApi<void>(`/api/mes-forums/${id}?version=${version}`, { method: "DELETE" });
export const cloreForum = (id: string) =>
  envoyerJson<ForumAnime>(`/api/mes-forums/${id}/clore`, {});
export const rouvrirForum = (id: string) =>
  envoyerJson<ForumAnime>(`/api/mes-forums/${id}/rouvrir`, {});
export const chargerAnimation = (id: string) =>
  requeteApi<AnimationForum>(`/api/mes-forums/${id}/animation`);
// `etat` : celui du message quand la personne a décidé. Si un collègue a décidé entre-temps, l'API refuse.
export type MotifAnimation = Schemas["MotifAnimation"];
export type EtatMessageLu = Schemas["RetraitEntree"]["etat"];
export const retirerMessage = (messageId: string, motif: MotifAnimation, etat: EtatMessageLu) =>
  envoyerJson<void>(`/api/mes-forums/messages/${messageId}/retirer`, { motif, etat });
export const retablirMessage = (messageId: string) =>
  envoyerJson<void>(`/api/mes-forums/messages/${messageId}/retablir`, {});
export const exclureDuForum = (id: string, messageId: string, motif: MotifAnimation) =>
  envoyerJson<void>(`/api/mes-forums/${id}/exclusions`, { message_id: messageId, motif });
export const readmettreDansForum = (id: string, exclusionId: string) =>
  requeteApi<void>(`/api/mes-forums/${id}/exclusions/${exclusionId}`, { method: "DELETE" });

export const adminChargerForums = (
  filtres: { visibilite?: VisibiliteForum; recherche?: string; page?: number } = {},
) => requeteApi<PageForumsAdmin>(avecParametres("/api/admin/forums", filtres));
export const adminChargerSignalementsForums = () =>
  requeteApi<SignalementForum[]>("/api/admin/forums/signalements");
export const adminChargerForum = (id: string) =>
  requeteApi<ForumAdminDetail>(`/api/admin/forums/${encodeURIComponent(id)}`);
export const adminChargerMessagesForum = (id: string, page = 1) =>
  requeteApi<PageMessagesAdmin>(avecParametres(`/api/admin/forums/${id}/messages`, { page }));
export const adminRetirerMessageForum = (messageId: string, motif: string, etat: EtatMessageLu) =>
  envoyerJson<void>(`/api/admin/forums/messages/${messageId}/retirer`, { motif, etat });
export const adminClasserMessageForum = (messageId: string) =>
  envoyerJson<void>(`/api/admin/forums/messages/${messageId}/classer`, {});
export const adminChangerForum = (
  id: string,
  action: "clore" | "retirer" | "rouvrir",
  motif?: string,
) => envoyerJson<ForumAdminDetail>(`/api/admin/forums/${id}/${action}`, motif ? { motif } : {});
export const adminExclureDuForum = (id: string, messageId: string, motif: string) =>
  envoyerJson<void>(`/api/admin/forums/${id}/exclusions`, { message_id: messageId, motif });
export const adminReadmettreDansForum = (id: string, exclusionId: string) =>
  requeteApi<void>(`/api/admin/forums/${id}/exclusions/${exclusionId}`, { method: "DELETE" });

// Championnat Génie Imhotep (spec 068) : la fiche du club, puis l'équipe.
const GENIE_CLUB = "/api/mon-club/genie-imhotep";
export const chargerGenieClub = () => requeteApi<VueGenieClub>(GENIE_CLUB);
export const enregistrerGenieClub = (fiche: FicheGenieEntree) =>
  envoyerJson<VueGenieClub>(GENIE_CLUB, fiche, "PUT");
export const envoyerGenieClub = (version: number, attestation: boolean) =>
  envoyerJson<VueGenieClub>(`${GENIE_CLUB}/envoyer`, { version, attestation });

const GENIE_ADMIN = "/api/admin/genie-imhotep";
export const chargerEditionsGenie = () =>
  requeteApi<Schemas["EditionsGenieAdmin"]>(`${GENIE_ADMIN}/editions`);
export const chargerEditionGenie = (id: string) =>
  requeteApi<EditionGenieAdmin>(`${GENIE_ADMIN}/editions/${id}`);
export const creerEditionGenie = (entree: EditionGenieEntree) =>
  envoyerJson<EditionGenieAdmin>(`${GENIE_ADMIN}/editions`, entree);
export const modifierEditionGenie = (id: string, entree: EditionGenieModification) =>
  envoyerJson<EditionGenieAdmin>(`${GENIE_ADMIN}/editions/${id}`, entree, "PATCH");
export const chargerInscriptionsGenie = (editionId: string) =>
  requeteApi<Schemas["InscriptionsGenieAdmin"]>(
    `${GENIE_ADMIN}/editions/${editionId}/inscriptions`,
  );
// Le CSV des participants : un refus de l'API (double authentification, droit) se lit comme un message.
export async function exporterInscriptionsGenie(editionId: string): Promise<Blob> {
  let reponse: Response;
  try {
    reponse = await envoyer(`${GENIE_ADMIN}/editions/${editionId}/export.csv`, { method: "GET" });
  } catch {
    throw new ErreurApi(0, MESSAGE_INDISPONIBLE);
  }
  if (!reponse.ok) {
    const corps = (await reponse.json().catch(() => null)) as { detail?: unknown } | null;
    throw new ErreurApi(
      reponse.status,
      typeof corps?.detail === "string" ? corps.detail : MESSAGE_INDISPONIBLE,
    );
  }
  return reponse.blob();
}
export const chargerInscriptionGenie = (id: string) =>
  requeteApi<InscriptionGenieAdmin>(`${GENIE_ADMIN}/inscriptions/${id}`);
export const validerInscriptionGenie = (id: string, version: number) =>
  envoyerJson<InscriptionGenieAdmin>(`${GENIE_ADMIN}/inscriptions/${id}/valider`, { version });
export const renvoyerInscriptionGenie = (id: string, version: number, motif: string) =>
  envoyerJson<InscriptionGenieAdmin>(`${GENIE_ADMIN}/inscriptions/${id}/renvoyer`, {
    version,
    motif,
  });
export const cloreEditionGenie = (id: string, version: number) =>
  envoyerJson<EditionGenieAdmin>(`${GENIE_ADMIN}/editions/${id}/clore`, { version });
export const chargerResultatsGenie = (editionId: string) =>
  requeteApi<ResultatsGenieAdmin>(`${GENIE_ADMIN}/editions/${editionId}/resultats`);
export const saisirRencontreGenie = (editionId: string, entree: RencontreGenieEntree) =>
  envoyerJson<RencontreGenieAdmin>(`${GENIE_ADMIN}/editions/${editionId}/rencontres`, entree);
export const corrigerRencontreGenie = (id: string, entree: RencontreGenieModification) =>
  envoyerJson<RencontreGenieAdmin>(`${GENIE_ADMIN}/rencontres/${id}`, entree, "PATCH");
// La version évite de supprimer une rencontre qu'un autre vient de corriger (409).
export const supprimerRencontreGenie = (id: string, version: number) =>
  requeteApi<void>(`${GENIE_ADMIN}/rencontres/${id}?version=${version}`, { method: "DELETE" });
export const qualifierClubGenie = (
  editionId: string,
  entree: { etape: EtapeGenie; club_id: string; motif: string },
) =>
  envoyerJson<QualificationGenieAdmin>(
    `${GENIE_ADMIN}/editions/${editionId}/qualifications`,
    entree,
  );
export const retirerQualificationGenie = (id: string) =>
  requeteApi<void>(`${GENIE_ADMIN}/qualifications/${id}`, { method: "DELETE" });
export const chargerPrimesGenie = (editionId: string) =>
  requeteApi<PrimesGenieAdmin>(`${GENIE_ADMIN}/editions/${editionId}/primes`);
export const primerJoueurGenie = (
  editionId: string,
  entree: { eleve_id: string; distinction: string; rang: number },
) => envoyerJson<void>(`${GENIE_ADMIN}/editions/${editionId}/primes`, entree);
export const retirerPrimeGenie = (id: string) =>
  requeteApi<void>(`${GENIE_ADMIN}/primes/${id}`, { method: "DELETE" });

// Le palmarès public des éditions saisies dans l'admin (la 1re reste en données figées dans le site).
export const chargerEditionsGeniePubliques = () =>
  requeteApi<Schemas["EditionsGeniePublic"]>("/api/genie-imhotep/editions");
export const chargerEditionGeniePublique = (annee: string) =>
  requeteApi<EditionGeniePublic>(`/api/genie-imhotep/editions/${encodeURIComponent(annee)}`);

// Annonces en popup (spec 069) ------------------------------------------------------------------------------------

export type AnnonceAdmin = components["schemas"]["AnnonceAdmin"];
export type AnnoncePublique = components["schemas"]["AnnoncePublique"];
export type EntreeAnnonce = {
  titre: string;
  texte_alternatif: string;
  lien: string | null;
  debut: string;
  fin: string;
};

const ANNONCES = "/api/admin/annonces";
export const chargerAnnonces = () => requeteApi<components["schemas"]["ListeAnnonces"]>(ANNONCES);
export const chargerAnnonceEnCours = () =>
  requeteApi<AnnoncePublique | null>("/api/annonces/en-cours");

// Envoi avec progression : une affiche peut peser 8 Mo sur une connexion lente.
export function creerAnnonce(
  champs: EntreeAnnonce,
  fichier: File,
  progression: (fraction: number) => void,
): Promise<AnnonceAdmin> {
  const donnees = new FormData();
  for (const [cle, valeur] of Object.entries(champs)) if (valeur) donnees.append(cle, valeur);
  donnees.append("fichier", fichier);
  return envoyerFormulairePhoto<AnnonceAdmin>(ANNONCES, donnees, progression);
}
export const modifierAnnonce = (id: string, version: number, champs: EntreeAnnonce) =>
  envoyerJson<AnnonceAdmin>(`${ANNONCES}/${id}`, { ...champs, version }, "PUT");
export function remplacerImageAnnonce(
  id: string,
  version: number,
  fichier: File,
  progression: (fraction: number) => void,
): Promise<AnnonceAdmin> {
  const donnees = new FormData();
  donnees.append("version", String(version));
  donnees.append("fichier", fichier);
  return envoyerFormulairePhoto<AnnonceAdmin>(
    `${ANNONCES}/${id}/image`,
    donnees,
    progression,
    "PUT",
  );
}
export const arreterAnnonce = (id: string, version: number) =>
  envoyerJson<AnnonceAdmin>(`${ANNONCES}/${id}/arreter?version=${version}`);
export const supprimerAnnonce = (id: string, version: number) =>
  requeteApi<void>(`${ANNONCES}/${id}?version=${version}`, { method: "DELETE" });

// Le module « Classement » (spec 079) : super-administrateur seulement.
const CLASSEMENT_ADMIN = "/api/admin/classement";
export type ClassementGestion = Schemas["ClassementGestion"];
export type LigneGestion = Schemas["LigneGestion"];
export type DemandeClassement = Schemas["DemandeClassement"];
export type DemandesClassement = Schemas["DemandesClassement"];
export type DecisionsClassement = Schemas["DecisionsClassement"];
export type DecisionClassement = Schemas["DecisionClassement"];
export type ResumeClassement = Schemas["ResumeClassement"];
export type BilanLot = Schemas["BilanLot"];
export type GesteClassement = Schemas["GesteEntree"]["geste"];
type Parametres = Record<string, string | number | readonly string[] | null | undefined>;

export const chargerClassementGestion = (filtres: Parametres) =>
  requeteApi<ClassementGestion>(avecParametres(CLASSEMENT_ADMIN, filtres));
export const agirSurLeClassement = (corps: Schemas["GesteEntree"]) =>
  envoyerJson<void>(`${CLASSEMENT_ADMIN}/gestes`, corps);
export const chargerClassementAValider = (filtres: Parametres) =>
  requeteApi<DemandesClassement>(avecParametres(`${CLASSEMENT_ADMIN}/a-valider`, filtres));
export const deciderClassement = (corps: Schemas["LotClassementEntree"]) =>
  envoyerJson<BilanLot>(`${CLASSEMENT_ADMIN}/a-valider/decision`, corps);
export const chargerDecisionsClassement = (filtres: Parametres) =>
  requeteApi<DecisionsClassement>(avecParametres(`${CLASSEMENT_ADMIN}/decisions`, filtres));
export const chargerResumeClassement = () =>
  requeteApi<ResumeClassement>(`${CLASSEMENT_ADMIN}/resume`);

// L'écran « Demandes » (spec 079) : suppressions de compte et départs d'un club.
const DEMANDES = "/api/admin/demandes";
export type DemandesListe = Schemas["DemandesListe"];
export type DemandeLigne = Schemas["DemandeLigne"];
export type DemandesComptes = Schemas["DemandesComptes"];
export type FileDemandes = "suppressions" | "departs";

export const chargerDemandes = (filtres: Parametres) =>
  requeteApi<DemandesListe>(avecParametres(DEMANDES, filtres));
export const compterDemandes = () => requeteApi<DemandesComptes>(`${DEMANDES}/compte`);
export const deciderDemande = (
  id: string,
  corps: Schemas["app__validations__schemas__DecisionEntree"],
) => envoyerJson<DemandesComptes>(`${DEMANDES}/${id}/decision`, corps);
