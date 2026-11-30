from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EtatSitePublic(BaseModel):
    """État visible par le client, sans détail sensible."""

    model_config = ConfigDict(extra="forbid")

    maintenance: bool
    # L'adresse du site officiel, quand l'annonce s'applique à celui qui demande (spec 054).
    site_officiel: str | None = None


class EtatMaintenance(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    maintenance_active: bool
    active_le: datetime | None


class MiseAJourMaintenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    maintenance_active: bool


class EtatAnnonce(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    annonce_active: bool
    annonce_le: datetime | None


class MiseAJourAnnonce(BaseModel):
    model_config = ConfigDict(extra="forbid")

    annonce_active: bool
