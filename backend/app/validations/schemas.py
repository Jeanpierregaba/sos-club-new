from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field

from app.admin.schemas import _sans_nul
from app.comptes.models import Role
from app.validations.models import CauseDemande, Demandeur, EtatDemande, TypeDemande

# Les files de l'écran « Demandes » : une suppression, ou un départ d'un club (retrait ou changement d'établissement).
File = Literal["suppressions", "departs"]


class DemandeLigne(BaseModel):
    """Une demande, vue par l'équipe : nom complet de la personne, réservé à l'espace administrateur."""

    id: UUID
    type: TypeDemande
    etat: EtatDemande
    cause: CauseDemande | None
    utilisateur_id: UUID | None
    prenom: str | None
    nom: str | None
    role: Role | None
    club_nom: str | None
    dre_code: str | None
    etablissement_demande: str | None
    motif: str | None
    par: Demandeur
    demandeur: str | None
    cree_le: datetime
    en_retard: bool
    decide_le: datetime | None
    motif_decision: str | None
    effet: dict[str, Any] | None
    version: int


class DemandesListe(BaseModel):
    elements: list[DemandeLigne]
    total: int
    par_page: int
    # Ce que le collaborateur peut faire : l'écran ne montre pas les boutons sinon.
    peut_decider: bool
    super_admin: bool


class DemandesComptes(BaseModel):
    en_cours: int
    en_retard: int


class DecisionEntree(BaseModel):
    valider: bool
    version: Annotated[int, Field(ge=1)]
    motif: Annotated[str | None, Field(max_length=500), AfterValidator(lambda v: _sans_nul(v) if v else v)] = None
    sortir_du_classement: bool = False
