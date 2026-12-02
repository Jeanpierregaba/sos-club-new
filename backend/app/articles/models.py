"""L'article à la une (spec 061) : une seule ligne, choisie par l'équipe."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ArticleALaUne(Base):
    """Une seule ligne : deux choix simultanés ne font jamais deux unes. Sans ligne, la une est le dernier publié."""

    __tablename__ = "article_a_la_une"
    __table_args__ = (CheckConstraint("id = 1", name="ligne_unique"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, server_default=text("1"))
    contenu_id: Mapped[UUID] = mapped_column(ForeignKey("contenu.id", ondelete="CASCADE"), unique=True)
    choisi_par_id: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    choisi_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
