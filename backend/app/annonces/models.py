"""Annonces en popup (spec 069, ADR-0021) : une image affichée sur le site pendant une période.

L'image vit dans le stockage (ADR-0010) sous des clés tirées par l'API ; une image remplacée change de clé.
L'annonce en cours se calcule à la lecture : aucune tâche planifiée ne l'active ni ne l'arrête.
"""

from datetime import datetime
from uuid import UUID, uuid7

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Suivi


class Annonce(Suivi, Base):
    __tablename__ = "annonce"
    __table_args__ = (
        CheckConstraint("fin > debut", name="periode_valide"),
        Index("ix_annonce_debut_fin", "debut", "fin"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    # Pour l'équipe seulement : jamais affiché au public.
    titre: Mapped[str] = mapped_column(String(120))
    texte_alternatif: Mapped[str] = mapped_column(String(300))
    # Une page du site (« /agenda/… ») ou une adresse https.
    lien: Mapped[str | None] = mapped_column(String(500))
    debut: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fin: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    image_grande: Mapped[str] = mapped_column(String(120))
    image_vignette: Mapped[str] = mapped_column(String(120))
    cree_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))

    __mapper_args__ = {"version_id_col": Suivi.version}  # noqa: RUF012
