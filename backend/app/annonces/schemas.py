"""Schémas des annonces (spec 069) : la gestion dans l'espace admin, et l'annonce en cours pour le site."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints

Titre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
TexteAlternatif = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]
Lien = Annotated[str | None, StringConstraints(strip_whitespace=True, max_length=500)]

EtatAnnonce = Literal["programmee", "en_cours", "terminee"]


class AnnonceEntree(BaseModel):
    """Les champs d'une annonce. La période et le lien sont vérifiés par le service, avec un message clair."""

    model_config = ConfigDict(extra="forbid")

    titre: Titre
    texte_alternatif: TexteAlternatif
    lien: Lien = None
    debut: AwareDatetime
    fin: AwareDatetime


class AnnonceModification(AnnonceEntree):
    version: int


class AnnonceAdmin(BaseModel):
    id: UUID
    titre: str
    texte_alternatif: str
    lien: str | None
    debut: datetime
    fin: datetime
    etat: EtatAnnonce
    # Adresses de l'aperçu dans l'admin ; elles changent avec l'image.
    image: str
    vignette: str
    version: int
    cree_le: datetime
    modifie_le: datetime


class ListeAnnonces(BaseModel):
    annonces: list[AnnonceAdmin]


class AnnoncePublique(BaseModel):
    id: UUID
    image: str
    texte_alternatif: str
    lien: str | None
    # Change à chaque modification : une annonce modifiée se montre de nouveau, même déjà fermée dans la visite.
    version: int
