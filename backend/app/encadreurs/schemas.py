from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.comptes.champs import Requis100, Telephone, TelephoneObligatoire, Texte100
from app.comptes.service import LONGUEUR_MAX_MOT_DE_PASSE
from app.encadreurs.models import EtatVerification, Fonction
from app.points.schemas import ResumePoints
from app.referentiel.schemas import EtablissementRattache, Proposition


def _precision(valeur: str | None) -> str | None:
    if valeur is None:
        return None
    return " ".join(valeur.split()) or None


def _motif(valeur: str) -> str:
    propre = " ".join(valeur.split())
    if len(propre) < 3:
        raise ValueError("Indique un motif d'au moins 3 caractères")
    return propre


Motif = Annotated[str, Field(max_length=500), AfterValidator(_motif)]
Precision = Annotated[str | None, Field(max_length=100), AfterValidator(_precision)]


# Inscription et espace de l'encadreur ---------------------------------------------------------------------------


class InscriptionEncadreur(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prenom: str = Field(max_length=100)
    nom: str = Field(max_length=100)
    email: str = Field(max_length=254)
    # Obligatoire depuis la spec 030 : l'équipe joint l'encadreur pour la vérification.
    telephone: TelephoneObligatoire
    identifiant: str = Field(max_length=60)
    mot_de_passe: str = Field(max_length=LONGUEUR_MAX_MOT_DE_PASSE)
    fonction: Fonction
    fonction_precision: Precision = None
    discipline: Texte100 = None
    commune: Requis100
    # Les deux cases du formulaire : vérifiées ici, pas seulement par le site.
    charte: Literal[True]
    consentement: Literal[True]
    etablissement_id: UUID | None = None
    proposition: Proposition | None = None

    @model_validator(mode="after")
    def coherent(self) -> InscriptionEncadreur:
        if (self.etablissement_id is None) == (self.proposition is None):
            raise ValueError("Choisis un établissement de la liste ou propose le tien")
        if self.fonction is Fonction.autre and not self.fonction_precision:
            raise ValueError("Précise ta fonction")
        if self.fonction is not Fonction.autre:
            self.fonction_precision = None
        return self


class EspaceEncadreur(BaseModel):
    etat: EtatVerification
    demande_le: datetime
    decide_le: datetime | None
    motif_refus: str | None
    fonction: Fonction
    fonction_precision: str | None
    discipline: str | None
    commune: str | None
    email: str | None
    telephone: str | None
    etablissement: EtablissementRattache
    # Spec 077 : l'établissement où il avait été validé, tant que son changement attend ou a été refusé.
    etablissement_precedent: EtablissementRattache | None = None
    version: int
    # Seulement pour un compte actif : rien n'est gagné avant la vérification.
    points: ResumePoints | None


class ProfilEncadreurModification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Annotated[int, Field(ge=1)]
    # Le téléphone se change mais ne s'efface plus (spec 030).
    telephone: Telephone = None
    etablissement_id: UUID | None = None
    fonction: Fonction | None = None
    fonction_precision: Precision = None
    # Une chaîne vide efface la discipline.
    discipline: Texte100 = None


# Vérification par l'espace admin -------------------------------------------------------------------------------


class DemandeEncadreur(BaseModel):
    """Une ligne de la file : tout ce qu'il faut pour vérifier la personne, sans ouvrir sa fiche."""

    id: UUID
    identifiant: str
    prenom: str
    nom: str
    email: str | None
    telephone: str | None
    fonction: Fonction
    fonction_precision: str | None
    discipline: str | None
    commune: str | None = None
    etablissement: EtablissementRattache
    # Spec 077 : rempli pour un changement d'établissement, vide pour une inscription.
    etablissement_precedent: EtablissementRattache | None = None
    etat: EtatVerification
    demande_le: datetime
    decide_le: datetime | None
    motif_refus: str | None
    # Celle du profil vérifié : l'activation la renvoie, pour ne pas activer un profil modifié entre-temps.
    version: int


class FileEncadreurs(BaseModel):
    total: int
    demandes: list[DemandeEncadreur]


class ActivationEntree(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Annotated[int, Field(ge=1)] | None = None


class RefusEntree(BaseModel):
    model_config = ConfigDict(extra="forbid")

    motif: Motif
    # Celle du profil vérifié : même garde-fou qu'à l'activation.
    version: Annotated[int, Field(ge=1)] | None = None
