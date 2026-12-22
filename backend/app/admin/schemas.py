from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.admin.catalogue import Action
from app.admin.models import FormatExport, StatutExport, TypeExport
from app.cartes.schemas import CarteAdmin
from app.clubs.models import EtatClub
from app.comptes.champs import Requis100, Telephone, Texte100
from app.comptes.models import Role, StatutCompte
from app.eleves.models import Classe
from app.encadreurs.models import EtatVerification, Fonction
from app.points.schemas import PageRegistre, ResumePoints
from app.referentiel.schemas import EtablissementRattache

Motif = Field(min_length=3, max_length=500)


def _sans_nul(valeur: str) -> str:
    if "\x00" in valeur:
        raise ValueError("Ce texte contient un caractère interdit")
    return valeur


MotifNet = Annotated[str, Motif, AfterValidator(_sans_nul)]


class Droit(BaseModel):
    module: str
    action: Action


class AdminMoi(BaseModel):
    id: UUID
    identifiant: str
    prenom: str
    nom: str
    email: str | None
    super_admin: bool
    perimetre_dre: str | None
    droits: list[Droit]
    double_auth_active: bool
    double_auth_requise: bool
    # Les compteurs du menu : None sans le droit de consulter la file (specs 018 et 019).
    encadreurs_a_verifier: int | None = None
    clubs_a_valider: int | None = None
    # Contenus en attente de modération dans le périmètre (spec 023).
    contenus_a_moderer: int | None = None
    # Spec 079 : demandes de suppression et de départ à décider, sorties et baisses du classement à valider.
    demandes_a_decider: int | None = None
    classement_a_valider: int | None = None
    # L'annonce du site officiel remplace la bêta (spec 054, preprod seulement).
    annonce_active: bool = False
    # Spec 060 : il entre pendant une maintenance (super-administrateur, ou « Maintenance : modifier »).
    passe_maintenance: bool = False


class ModuleCatalogue(BaseModel):
    id: str
    libelle: str
    actions: list[Action]
    # Spec 060 : droit emprunté à un autre module, ou effet à connaître.
    note: str | None = None


class ReserveCatalogue(BaseModel):
    """Ce qui reste au seul super-administrateur : affiché, jamais cochable (spec 060)."""

    id: str
    libelle: str
    detail: str


class RoleCatalogue(BaseModel):
    id: UUID
    libelle: str
    actif: bool
    version: int
    droits: list[Droit]


class Catalogue(BaseModel):
    modules: list[ModuleCatalogue]
    actions: dict[Action, str]
    sensibles: list[Droit]
    reserves: list[ReserveCatalogue]
    roles: list[RoleCatalogue]
    # Toutes les DRE du référentiel pour afficher un périmètre ; les actives seules pour en choisir un (spec 016).
    dre: dict[str, str]
    dre_actives: list[str]


# Double authentification ------------------------------------------------------------------------------------


class Enrolement(BaseModel):
    secret: str
    qr_svg: str


class CodeSaisi(BaseModel):
    code: str = Field(min_length=6, max_length=40)


class CodesSecours(BaseModel):
    codes: list[str]


# Collaborateurs ---------------------------------------------------------------------------------------------

StatutCollaborateur = Literal["invitation_envoyee", "invitation_expiree", "actif", "suspendu", "revoque"]


class InvitationEntree(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    prenom: str = Field(min_length=1, max_length=100)
    nom: str = Field(min_length=1, max_length=100)
    role_id: UUID | None = None
    # La version du rôle affichée : s'il a changé depuis, ses anciens droits ne sont pas donnés.
    role_version: int | None = None
    perimetre_dre: str | None = None
    fin_acces: datetime | None = None
    droits: list[Droit] = []


class DroitsEntree(BaseModel):
    version: int
    role_id: UUID | None = None
    # La version du rôle affichée : s'il a changé depuis, ses anciens droits ne sont pas donnés.
    role_version: int | None = None
    droits: list[Droit]
    perimetre_dre: str | None = None
    fin_acces: datetime | None = None
    motif: MotifNet


class MotifEntree(BaseModel):
    motif: MotifNet


class MotifEffacement(BaseModel):
    """Spec 063 : la demande écrite reçue (qui, quand) ; 10 caractères au moins."""

    motif: Annotated[str, Field(min_length=10, max_length=500), AfterValidator(_sans_nul)]


class EffacementInscrit(BaseModel):
    """Spec 079 : effacé tout de suite par qui peut valider les suppressions ; sinon, une demande attend l'équipe."""

    efface: bool


class CollaborateurResume(BaseModel):
    id: UUID
    email: str
    prenom: str
    nom: str
    identifiant: str | None
    # Nul sans rôle. `sur_mesure` : ses droits s'écartent du rôle, dont les changements ne le touchent plus.
    role_id: UUID | None
    sur_mesure: bool
    perimetre_dre: str | None
    super_admin: bool
    statut: StatutCollaborateur
    fin_acces: datetime | None
    double_auth_active: bool
    nb_droits_sensibles: int
    revu_le: datetime | None
    cree_le: datetime


class EmailEnAttente(BaseModel):
    email: str
    expire_le: datetime


class CollaborateurDetail(CollaborateurResume):
    version: int
    droits: list[Droit]
    email_en_attente: EmailEnAttente | None
    # Après un changement d'adresse, pas de réinitialisation de la double authentification avant cette date.
    double_auth_protegee_jusqu_au: datetime | None
    invitation_expire_le: datetime | None
    invitation_envoi: str | None


class InvitationCree(BaseModel):
    collaborateur: CollaborateurDetail
    # Hors production et sans SMTP seulement : le lien à transmettre soi-même.
    lien_de_test: str | None = None


class ActivationInfo(BaseModel):
    prenom: str
    email: str
    double_auth_requise: bool


class JetonEntree(BaseModel):
    jeton: str = Field(min_length=1, max_length=100)


class ActivationEntree(BaseModel):
    jeton: str = Field(min_length=1, max_length=100)
    identifiant: str = Field(min_length=3, max_length=30)
    mot_de_passe: str = Field(min_length=8, max_length=256)


# Rôles et accès (spec 059) ----------------------------------------------------------------------------------


Nom100 = Annotated[Requis100, AfterValidator(_sans_nul)]


class RoleEntree(BaseModel):
    nom: Nom100
    description: Annotated[
        str | None, Field(max_length=300), AfterValidator(lambda v: _sans_nul(v or "").strip() or None)
    ] = None
    droits: list[Droit]
    motif: MotifNet


class RoleModifEntree(RoleEntree):
    version: int
    # Les collaborateurs montrés par l'aperçu : s'ils ont changé, l'enregistrement est refusé.
    suiveurs: list[UUID] = []


class RoleApercuEntree(BaseModel):
    droits: list[Droit]


class PersonneTouchee(BaseModel):
    id: UUID
    nom: str
    double_auth_a_activer: bool = False


class ApercuRole(BaseModel):
    version: int
    ajoutes: list[Droit]
    retires: list[Droit]
    touches: list[PersonneTouchee]


class RoleResume(BaseModel):
    id: UUID
    nom: str
    description: str | None
    actif: bool
    version: int
    nb_suivent: int
    nb_sur_mesure: int
    nb_droits: int
    nb_droits_sensibles: int


class RoleDetail(RoleResume):
    droits: list[Droit]
    sur_mesure: list[PersonneTouchee]


class CompteEntree(BaseModel):
    version: int
    prenom: Nom100
    nom: Nom100
    # Nul pour un invité, qui n'en a pas encore.
    identifiant: str | None = Field(default=None, max_length=30)
    motif: MotifNet


class EmailEntree(BaseModel):
    version: int
    email: Annotated[str, Field(min_length=3, max_length=254), AfterValidator(_sans_nul)]
    motif: MotifNet
    code: str = Field(min_length=6, max_length=40)


class EmailChange(BaseModel):
    collaborateur: CollaborateurDetail
    # Hors production et sans SMTP seulement.
    lien_de_test: str | None = None


class SuperAdminEntree(BaseModel):
    version: int
    motif: MotifNet
    code: str = Field(min_length=6, max_length=40)


class RetraitSuperAdminEntree(SuperAdminEntree):
    role_id: UUID | None = None
    # La version du rôle affichée : s'il a changé depuis, ses anciens droits ne sont pas donnés.
    role_version: int | None = None
    droits: list[Droit]


class ConfirmationEmailInfo(BaseModel):
    prenom: str
    email: str


# Inscrits ---------------------------------------------------------------------------------------------------


class Inscrit(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    identifiant: str
    prenom: str
    nom: str
    email: str | None
    telephone: str | None
    role: Role
    statut: StatutCompte
    consentement_le: datetime | None
    cree_le: datetime


class PageInscrits(BaseModel):
    total: int
    page: int
    par_page: int
    inscrits: list[Inscrit]


class ReferenceJournal(BaseModel):
    """Un club, un établissement ou une IESG d'une entrée du journal (spec 076)."""

    id: UUID
    nom: str


class DreJournal(BaseModel):
    code: str
    nom: str | None


class PersonneJournal(BaseModel):
    """La personne concernée par une entrée du journal, telle qu'elle est aujourd'hui (spec 076). `libelle` est vide
    si le compte n'existe plus ; un compte effacé (spec 063) ne montre plus de nom."""

    id: UUID
    profil: Role | None
    libelle: str | None
    identifiant: str | None
    pseudonyme: str | None
    efface: bool


class EvenementJournal(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    quand: datetime
    auteur_id: UUID | None
    auteur_libelle: str | None
    action: str
    cible_type: str | None
    cible_id: str | None
    perimetre: str | None
    details: dict[str, Any]


class OperationJournal(EvenementJournal):
    """Une entrée de la page du journal, avec son contexte d'aujourd'hui (spec 076)."""

    # Le profil du compte de l'auteur ; vide sans auteur ou si le compte n'existe plus.
    auteur_profil: Role | None
    cible_libelle: str | None
    concerne: PersonneJournal | None
    club: ReferenceJournal | None
    etablissement: ReferenceJournal | None
    iesg: ReferenceJournal | None
    dre: DreJournal | None


class EntreeJournal(OperationJournal):
    """La fiche d'une entrée : le libellé des identifiants connus de ses détails et, pour un super-administrateur
    seulement, l'adresse réseau enregistrée."""

    references: dict[str, str]
    adresse_ip: str | None


class ClubInscrit(BaseModel):
    """Le club d'un élève, vu dans sa fiche admin (spec 019). Aucune donnée nominative de plus."""

    id: UUID
    nom: str
    etat: EtatClub
    president: bool
    motif_refus: str | None = None


class ProfilEleveAdmin(BaseModel):
    pseudonyme: str
    classe: Classe
    charte_version: str
    etablissement: EtablissementRattache
    points: ResumePoints
    # Sa demande ou son club (spec 019), priorité à l'actif puis à l'attente.
    club: ClubInscrit | None = None
    # Spec 034 : la date de son passage en ancien élève (archives seulement, plus de récompense).
    ancien_eleve_le: datetime | None = None


class ProfilEncadreurAdmin(BaseModel):
    fonction: Fonction
    fonction_precision: str | None
    discipline: str | None = None
    commune: str | None = None
    charte_version: str
    etablissement: EtablissementRattache
    # Spec 077 : l'établissement où il avait été validé, tant que son changement n'est pas validé.
    etablissement_precedent: EtablissementRattache | None = None
    etat: EtatVerification
    demande_le: datetime
    decide_le: datetime | None
    # Nom du collaborateur qui a décidé, s'il existe encore.
    decide_par: str | None
    motif_refus: str | None
    points: ResumePoints


class InscritDetail(Inscrit):
    historique: list[EvenementJournal]
    # Pour un élève qui a son profil (spec 017) ; les comptes créés avant n'en ont pas.
    eleve: ProfilEleveAdmin | None = None
    # Pour un encadreur qui a son profil (spec 018).
    encadreur: ProfilEncadreurAdmin | None = None
    # Spec 040 : la carte numérique de l'élève ou de l'encadreur, sans le code du QR.
    carte: CarteAdmin | None = None
    # Spec 045 : la version du profil d'élève ou d'encadreur, renvoyée par une modification (verrou optimiste).
    version: int | None = None
    # Spec 079 : une demande d'effacement attend sa décision, et qui l'a faite (l'auteur seul peut l'annuler ici).
    suppression_demandee_le: datetime | None = None
    suppression_demandee_par: UUID | None = None


def _motif_long(valeur: str) -> str:
    propre = " ".join(valeur.split())
    if len(propre) < 10:
        raise ValueError("Indique un motif d'au moins 10 caractères")
    return propre


class ModificationInscrit(BaseModel):
    """Spec 045 : seuls les champs envoyés changent. Les règles sont celles de l'inscription."""

    model_config = ConfigDict(extra="forbid")

    motif: Annotated[str, Field(max_length=500), AfterValidator(_motif_long)]
    version: int | None
    prenom: Requis100 | None = None
    nom: Requis100 | None = None
    # Vide pour retirer l'e-mail d'un élève ; validé et normalisé par le service, comme à l'inscription.
    email: str | None = Field(default=None, max_length=254)
    telephone: Telephone = None
    classe: Classe | None = None
    fonction: Fonction | None = None
    fonction_precision: Texte100 = None
    discipline: Texte100 = None
    commune: Texte100 = None


class PseudonymeEntree(BaseModel):
    pseudonyme: str = Field(max_length=60)
    motif: str = Motif


class MotDePasseProvisoire(BaseModel):
    mot_de_passe: str


class PageJournal(BaseModel):
    total: int
    page: int
    par_page: int
    evenements: list[OperationJournal]


# Exports ----------------------------------------------------------------------------------------------------

Colonne = Literal[
    "identifiant", "nom", "prenom", "email", "telephone", "profil", "statut", "date_inscription", "consentement"
]


class FiltresInscrits(BaseModel):
    recherche: str | None = Field(default=None, max_length=100)
    profil: Role | None = None
    statut: StatutCompte | None = None
    inscrit_depuis: datetime | None = None
    inscrit_avant: datetime | None = None
    # La DRE de l'établissement de l'élève ou de l'encadrant ; le club dont il est membre actif.
    dre: str | None = Field(default=None, max_length=30)
    club_id: UUID | None = None


class ClubDuFiltre(BaseModel):
    id: UUID
    nom: str
    etablissement: str


class ExportEntree(BaseModel):
    type: TypeExport
    format: FormatExport
    filtres: FiltresInscrits = FiltresInscrits()
    colonnes: list[Colonne] = []
    finalite: str | None = Field(default=None, max_length=500)


class Apercu(BaseModel):
    nb_lignes: int
    plafond: int


class ExportResume(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: TypeExport
    format: FormatExport
    filtres: dict[str, Any]
    colonnes: list[str]
    finalite: str | None
    nb_lignes: int
    statut: StatutExport
    demandeur_libelle: str | None = None
    lien_expire_le: datetime
    telecharge_le: datetime | None
    cree_le: datetime


class ExportCree(BaseModel):
    export: ExportResume
    # À appeler tel quel : le jeton ne sert qu'une fois et seulement pendant 15 minutes.
    lien: str


# Tableau de bord --------------------------------------------------------------------------------------------


class Indicateur(BaseModel):
    id: str
    libelle: str
    valeur: int


class TableauDeBord(BaseModel):
    calcule_le: datetime
    comptes_par_profil: dict[Role, int]
    comptes_par_statut: dict[StatutCompte, int]
    inscriptions_30_jours: list[tuple[str, int]]
    indicateurs: list[Indicateur]
    # Libellé du semestre en cours ; None signale qu'aucun semestre n'est configuré pour aujourd'hui (spec 017).
    semestre_en_cours: str | None
    # Demandes d'encadreurs et de clubs en attente dans le périmètre ; None sans le droit de les consulter.
    encadreurs_a_verifier: int | None = None
    clubs_a_valider: int | None = None
    # Contenus en attente de modération dans le périmètre (spec 023).
    contenus_a_moderer: int | None = None
    derniers_evenements: list[EvenementJournal] | None


# Fiche complète d'un inscrit (spec 045) ----------------------------------------------------------------------


class TotauxInscrit(BaseModel):
    semestre: str | None
    points_semestre: int
    total: int


class SemestreInscrit(BaseModel):
    id: UUID
    libelle: str


class PointsInscrit(BaseModel):
    totaux: TotauxInscrit
    # Les semestres où la personne a des lignes, du plus récent au plus ancien : le choix du filtre.
    semestres: list[SemestreInscrit]
    registre: PageRegistre


class ResumeQuiz(BaseModel):
    quiz_valides: int
    tentatives: int
    echecs: int
    points: int
    # Spec 046 : temps de jeu des tentatives terminées hors essais, en secondes.
    temps_total_s: int
    temps_moyen_s: int


class QuizValide(BaseModel):
    quiz_id: UUID
    titre: str
    axe: str
    parcours: str
    place: int | None
    niveau: str | None
    premiere_reussite: datetime
    meilleur_score: int
    nb_questions: int
    reussites: int
    points: int
    temps_premiere_reussite_s: int
    # Moyenne des premières réussites des autres joueurs, absente sous le seuil de joueurs (spec 046).
    moyenne_nationale_s: int | None
    joueurs_nationaux: int
    tres_rapide: bool


class TentativeAdmin(BaseModel):
    id: UUID
    quiz_titre: str
    axe: str
    parcours: str
    place: int | None
    niveau: str | None
    commencee_le: datetime
    terminee_le: datetime | None
    etat: str
    essai: bool
    score: int | None
    nb_questions: int
    reussie: bool | None
    # Temps de jeu : du début à la dernière activité (spec 046).
    duree_s: int
    abandonnee: bool
    points: int | None


class PageTentatives(BaseModel):
    total: int
    page: int
    par_page: int
    tentatives: list[TentativeAdmin]


class QuestionTentative(BaseModel):
    """Une question d'une tentative vue par l'équipe (spec 046). Jamais la bonne réponse : elle relève de la banque."""

    rang: int
    enonce: str
    etat: Literal["juste", "fausse", "temps_ecoule", "non_posee", "en_cours"]
    reponse: str | None
    secondes: float | None


class DetailTentative(BaseModel):
    tentative: TentativeAdmin
    temps_imparti_s: float
    questions: list[QuestionTentative]


class QuizInscrit(BaseModel):
    resume: ResumeQuiz
    valides: list[QuizValide]
    tentatives: PageTentatives


class PlaceAdmin(BaseModel):
    place: int
    reussie_le: datetime | None
    quiz_titre: str | None
    # Spec 046 : temps de jeu et tentatives sur cette place, jusqu'à la réussite incluse.
    temps_s: int
    tentatives: int


class BadgeAdmin(BaseModel):
    rang: int
    nom: str
    palier: int
    obtenu_le: datetime
    # Spec 046 : temps de jeu depuis le badge précédent, cumulé depuis le début, et durée calendaire.
    temps_s: int
    temps_cumule_s: int
    duree_calendaire_s: int | None
    # La durée calendaire part du badge précédent, sinon de la première tentative de certification.
    depuis_badge_precedent: bool


class CertificatAdmin(BaseModel):
    numero: str
    etat: str
    delivre_le: datetime
    titulaire: str
    motif: str | None
    decide_le: datetime | None
    temps_cumule_s: int
    duree_calendaire_s: int | None


class CertificationInscrit(BaseModel):
    # Spec 046 : temps de jeu de toutes les tentatives de certification, rejeux compris.
    temps_total_s: int
    places: list[PlaceAdmin]
    badges: list[BadgeAdmin]
    certificats: list[CertificatAdmin]


class ContenuAdmin(BaseModel):
    id: UUID
    type: str
    type_libelle: str
    titre: str
    etat: str
    cree_le: datetime
    publie_le: datetime | None


class PageContenusInscrit(BaseModel):
    total: int
    page: int
    par_page: int
    contenus: list[ContenuAdmin]
