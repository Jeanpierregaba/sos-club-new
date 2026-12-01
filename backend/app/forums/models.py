"""Forums (spec 058, ADR-0017).

Un forum public passe par le moteur de modération : son sujet et ses messages sont des `contenu`. Un forum privé vit
dans ses propres tables : un message privé n'entre jamais dans `contenu`, aucune route publique ne peut donc le lire.
"""

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid7

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Suivi


class VisibiliteForum(StrEnum):
    prive = "prive"
    public = "public"


class EtatForum(StrEnum):
    ouvert = "ouvert"
    clos = "clos"
    # Retiré par l'équipe : plus personne ne le lit, sauf elle.
    retire = "retire"


class EtatMessage(StrEnum):
    visible = "visible"
    # Signalé : caché à tous jusqu'à la décision d'un encadreur du club ou de l'équipe.
    masque = "masque"
    retire = "retire"


class EtatSignalement(StrEnum):
    en_attente = "en_attente"
    rejete = "rejete"
    confirme = "confirme"


def _enum(enum: type[StrEnum], nom: str) -> Enum:
    return Enum(enum, name=nom, native_enum=False, create_constraint=True, length=20)


class Forum(Suivi, Base):
    __tablename__ = "forum"
    __table_args__ = (
        # Un public porte son sujet dans le moteur de modération ; un privé, dans cette table.
        CheckConstraint(
            "(visibilite = 'public' AND contenu_id IS NOT NULL AND titre IS NULL AND presentation IS NULL"
            " AND axe_code IS NULL)"
            " OR (visibilite = 'prive' AND contenu_id IS NULL AND titre IS NOT NULL AND presentation IS NOT NULL"
            " AND axe_code IS NOT NULL)",
            name="sujet_selon_visibilite",
        ),
        Index("ix_forum_club_id_etat", "club_id", "etat"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    club_id: Mapped[UUID] = mapped_column(ForeignKey("club.id", ondelete="RESTRICT"))
    cree_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    # Choisie à la création ; aucune route ne la change (ADR-0017).
    visibilite: Mapped[VisibiliteForum] = mapped_column(_enum(VisibiliteForum, "visibilite_forum"))
    etat: Mapped[EtatForum] = mapped_column(_enum(EtatForum, "etat_forum"), default=EtatForum.ouvert)
    contenu_id: Mapped[UUID | None] = mapped_column(ForeignKey("contenu.id", ondelete="CASCADE"), unique=True)
    titre: Mapped[str | None] = mapped_column(String(120))
    axe_code: Mapped[str | None] = mapped_column(ForeignKey("axe.code", ondelete="RESTRICT"))
    presentation: Mapped[str | None] = mapped_column(Text)
    # Le motif d'une clôture ou d'un retrait par l'équipe.
    motif: Mapped[str | None] = mapped_column(String(500))
    # Le dernier message : il ordonne les listes.
    dernier_message_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __mapper_args__ = {"version_id_col": Suivi.version}  # noqa: RUF012


class ForumMessage(Base):
    """Un message d'un forum privé."""

    __tablename__ = "forum_message"
    __table_args__ = (
        Index("ix_forum_message_forum_id_id", "forum_id", "id"),
        Index("ix_forum_message_auteur_id_cree_le", "auteur_id", "cree_le"),
        CheckConstraint("etat <> 'retire' OR retire_le IS NOT NULL", name="retrait_date"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    forum_id: Mapped[UUID] = mapped_column(ForeignKey("forum.id", ondelete="RESTRICT"))
    # Nul quand le compte est supprimé : le message reste, signé « Compte fermé ».
    auteur_id: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    texte: Mapped[str] = mapped_column(Text)
    reponse_a: Mapped[UUID | None] = mapped_column(ForeignKey("forum_message.id", ondelete="SET NULL"))
    etat: Mapped[EtatMessage] = mapped_column(_enum(EtatMessage, "etat_message_forum"), default=EtatMessage.visible)
    # Un message rétabli n'est plus masqué par un nouveau signalement.
    retabli_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retire_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    motif: Mapped[str | None] = mapped_column(String(500))
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForumSignalement(Base):
    __tablename__ = "forum_signalement"
    __table_args__ = (
        CheckConstraint("(message_id IS NULL) <> (contenu_id IS NULL)", name="une_cible"),
        CheckConstraint("etat = 'en_attente' OR decide_le IS NOT NULL", name="decision_datee"),
        # Un seul signalement par personne et par message.
        Index(
            "uq_forum_signalement_message",
            "message_id",
            "par",
            unique=True,
            postgresql_where=text("message_id IS NOT NULL"),
        ),
        Index(
            "uq_forum_signalement_contenu",
            "contenu_id",
            "par",
            unique=True,
            postgresql_where=text("contenu_id IS NOT NULL"),
        ),
        Index("ix_forum_signalement_forum_id_etat", "forum_id", "etat"),
        Index("ix_forum_signalement_par_cree_le", "par", "cree_le"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    forum_id: Mapped[UUID] = mapped_column(ForeignKey("forum.id", ondelete="RESTRICT"))
    message_id: Mapped[UUID | None] = mapped_column(ForeignKey("forum_message.id", ondelete="RESTRICT"))
    contenu_id: Mapped[UUID | None] = mapped_column(ForeignKey("contenu.id", ondelete="RESTRICT"))
    par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    motif: Mapped[str] = mapped_column(String(500))
    etat: Mapped[EtatSignalement] = mapped_column(
        _enum(EtatSignalement, "etat_signalement_forum"), default=EtatSignalement.en_attente
    )
    decide_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    decide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForumExclusion(Base):
    """Un élève qui n'écrit plus dans ce forum ; il le lit encore."""

    __tablename__ = "forum_exclusion"
    __table_args__ = (
        Index(
            "uq_forum_exclusion_en_cours",
            "forum_id",
            "eleve_id",
            unique=True,
            postgresql_where=text("levee_le IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    forum_id: Mapped[UUID] = mapped_column(ForeignKey("forum.id", ondelete="RESTRICT"))
    eleve_id: Mapped[UUID] = mapped_column(ForeignKey("utilisateur.id", ondelete="CASCADE"))
    par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    motif: Mapped[str] = mapped_column(String(500))
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    levee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
