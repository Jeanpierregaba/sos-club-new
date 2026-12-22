from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.clubs.schemas import AdhesionResume, ClubResume
from app.comptes.service import LONGUEUR_MAX_MOT_DE_PASSE
from app.eleves.models import Classe
from app.eleves.schemas_fiche import FicheEntree
from app.points.schemas import ResumePoints
from app.referentiel.schemas import EtablissementRattache, Proposition


class EtatInscription(BaseModel):
    ouvertes: bool
    version_charte: str


class InscriptionEntree(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prenom: str = Field(max_length=100)
    nom: str = Field(max_length=100)
    pseudonyme: str = Field(max_length=60)
    identifiant: str = Field(max_length=60)
    mot_de_passe: str = Field(max_length=LONGUEUR_MAX_MOT_DE_PASSE)
    email: str | None = Field(default=None, max_length=254)
    classe: Classe
    # Les deux cases du formulaire : vérifiées ici, pas seulement par le site.
    charte: Literal[True]
    consentement_parent: Literal[True]
    etablissement_id: UUID | None = None
    proposition: Proposition | None = None
    # La fiche d'adhésion (spec 030), complète.
    fiche: FicheEntree

    @model_validator(mode="after")
    def un_seul_etablissement(self) -> InscriptionEntree:
        if (self.etablissement_id is None) == (self.proposition is None):
            raise ValueError("Choisis un établissement de la liste ou propose le tien")
        return self


class EspaceEleve(BaseModel):
    pseudonyme: str
    classe: Classe
    email: str | None
    etablissement: EtablissementRattache
    version: int
    points: ResumePoints
    # Le club de cet Élève, ou sa demande en cours (spec 019) ; None sans demande.
    club: ClubResume | None = None
    # Son affiliation à un club (spec 020) : en cours, sinon la dernière, pour lire un motif de refus.
    adhesion: AdhesionResume | None = None
    # Fiche d'adhésion remplie (spec 030) : sinon, l'espace invite à la compléter.
    fiche_complete: bool = False
    # Spec 053 : la date limite de la fiche, le compte restreint une fois passée, et l'adhésion validée.
    fiche_avant_le: datetime | None = None
    restreint: bool = False
    membre: bool = False
    # Spec 079 : l'établissement demandé, qui attend la validation de l'équipe ; l'élève garde l'ancien jusque-là.
    etablissement_demande: EtablissementRattache | None = None


class ProfilModification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Annotated[int, Field(ge=1)]
    classe: Classe | None = None
    etablissement_id: UUID | None = None
    # Une chaîne vide efface l'email.
    email: str | None = Field(default=None, max_length=254)
