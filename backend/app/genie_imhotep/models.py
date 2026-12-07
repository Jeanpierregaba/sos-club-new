"""Championnat national Génie Imhotep (spec 068, ADR-0020).

Une édition, les inscriptions des clubs (fiche officielle), puis les rencontres de ses 5 phases. Une inscription est
une fiche administrative, hors du moteur de modération : élèves et encadrants y sont des références vers leur compte,
leurs nom, prénoms et classe se lisent à l'affichage. Seuls le contact facultatif d'un élève et les coordonnées du
chef d'établissement, qui n'existent nulle part ailleurs, sont saisis ici. Rien de cela n'est jamais public.

La qualification ne se stocke pas : elle se déduit des rencontres gagnées et des qualifiés sans rencontre.
"""

from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid7

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Suivi


def _enum(enum: type[StrEnum], nom: str) -> Enum:
    return Enum(enum, name=nom, native_enum=False, create_constraint=True, length=20)


class EtatInscriptionGenie(StrEnum):
    brouillon = "brouillon"
    envoyee = "envoyee"
    validee = "validee"
    # Renvoyée au club avec un motif : il peut la corriger, même après la clôture.
    a_corriger = "a_corriger"


class Bloc(StrEnum):
    titulaire = "titulaire"
    remplacant = "remplacant"


class Etape(StrEnum):
    """Les étapes de qualification, dans l'ordre. Les trois dernières forment la phase nationale."""

    prefectorale = "prefectorale"
    communale = "communale"
    inspectorale = "inspectorale"
    regionale = "regionale"
    quart = "quart"
    demi = "demi"
    finale = "finale"


ETAPES: tuple[Etape, ...] = tuple(Etape)
NATIONALES: frozenset[Etape] = frozenset({Etape.quart, Etape.demi, Etape.finale})
_NATIONALES_SQL = "('quart', 'demi', 'finale')"


class Edition(Suivi, Base):
    __tablename__ = "genie_edition"
    __table_args__ = (
        CheckConstraint("(inscriptions_du IS NULL) = (inscriptions_au IS NULL)", name="dates_ensemble"),
        CheckConstraint("inscriptions_du <= inscriptions_au", name="dates_dans_l_ordre"),
        CheckConstraint("numero >= 2", name="numero_apres_la_premiere"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    # La 1re édition reste en données figées dans le site : la base commence à la 2e.
    numero: Mapped[int] = mapped_column(SmallInteger, unique=True)
    # « 2026-2027 » : l'adresse publique de l'édition.
    annee_scolaire: Mapped[str] = mapped_column(String(9), unique=True)
    # Nulles tant que l'édition n'est pas planifiée.
    inscriptions_du: Mapped[date | None] = mapped_column(Date)
    inscriptions_au: Mapped[date | None] = mapped_column(Date)
    coup_envoi: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    close_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    close_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    champion_club_id: Mapped[UUID | None] = mapped_column(ForeignKey("club.id", ondelete="RESTRICT"))
    cree_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))

    __mapper_args__ = {"version_id_col": Suivi.version}  # noqa: RUF012


class Inscription(Suivi, Base):
    """La fiche d'un club pour une édition : une seule, que tous ses encadrants rattachés modifient."""

    __tablename__ = "genie_inscription"
    __table_args__ = (
        UniqueConstraint("edition_id", "club_id", name="uq_genie_inscription_club"),
        CheckConstraint("(etat = 'a_corriger') = (motif IS NOT NULL)", name="motif_si_a_corriger"),
        CheckConstraint("etat = 'brouillon' OR envoyee_le IS NOT NULL", name="envoi_date"),
        Index("ix_genie_inscription_edition_etat", "edition_id", "etat"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    edition_id: Mapped[UUID] = mapped_column(ForeignKey("genie_edition.id", ondelete="RESTRICT"))
    club_id: Mapped[UUID] = mapped_column(ForeignKey("club.id", ondelete="RESTRICT"), index=True)
    etat: Mapped[EtatInscriptionGenie] = mapped_column(
        _enum(EtatInscriptionGenie, "etat_genie_inscription"), default=EtatInscriptionGenie.brouillon
    )
    # Le référentiel ne connaît que la préfecture : la commune se saisit pour cette fiche.
    commune: Mapped[str | None] = mapped_column(String(100))
    chef_nom: Mapped[str | None] = mapped_column(String(100))
    chef_prenom: Mapped[str | None] = mapped_column(String(100))
    chef_telephone: Mapped[str | None] = mapped_column(String(30))
    chef_email: Mapped[str | None] = mapped_column(String(254))
    attestee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    envoyee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    envoyee_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    decide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decide_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    motif: Mapped[str | None] = mapped_column(String(500))
    cree_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))

    __mapper_args__ = {"version_id_col": Suivi.version}  # noqa: RUF012


class Participant(Base):
    """Un élève inscrit : une référence vers son compte, et son contact facultatif."""

    __tablename__ = "genie_participant"
    __table_args__ = (
        # Un élève n'est inscrit qu'une fois par édition, quel que soit le club.
        UniqueConstraint("edition_id", "eleve_id", name="uq_genie_participant_eleve"),
        UniqueConstraint("inscription_id", "bloc", "rang", name="uq_genie_participant_place"),
        CheckConstraint("rang BETWEEN 1 AND 6", name="rang_de_1_a_6"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    inscription_id: Mapped[UUID] = mapped_column(ForeignKey("genie_inscription.id", ondelete="CASCADE"))
    edition_id: Mapped[UUID] = mapped_column(ForeignKey("genie_edition.id", ondelete="RESTRICT"))
    eleve_id: Mapped[UUID] = mapped_column(ForeignKey("utilisateur.id", ondelete="RESTRICT"), index=True)
    bloc: Mapped[Bloc] = mapped_column(_enum(Bloc, "bloc_genie"))
    rang: Mapped[int] = mapped_column(SmallInteger)
    contact: Mapped[str | None] = mapped_column(String(30))


class EncadrantInscrit(Base):
    __tablename__ = "genie_encadrant"
    __table_args__ = (CheckConstraint("rang BETWEEN 1 AND 3", name="rang_de_1_a_3"),)

    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("genie_inscription.id", ondelete="CASCADE"), primary_key=True
    )
    encadreur_id: Mapped[UUID] = mapped_column(ForeignKey("utilisateur.id", ondelete="RESTRICT"), primary_key=True)
    rang: Mapped[int] = mapped_column(SmallInteger)


class Rencontre(Suivi, Base):
    __tablename__ = "genie_rencontre"
    __table_args__ = (
        CheckConstraint("club_a_id <> club_b_id", name="deux_clubs"),
        CheckConstraint("gagnant_id IN (club_a_id, club_b_id)", name="gagnant_parmi_eux"),
        CheckConstraint("points_a >= 0 AND points_b >= 0", name="points_positifs"),
        # Les 4 premières phases se jouent dans une DRE ; la nationale, entre toutes.
        CheckConstraint(f"(etape IN {_NATIONALES_SQL}) = (dre_code IS NULL)", name="dre_hors_nationale"),
        Index("ix_genie_rencontre_edition_etape", "edition_id", "etape"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    edition_id: Mapped[UUID] = mapped_column(ForeignKey("genie_edition.id", ondelete="RESTRICT"))
    etape: Mapped[Etape] = mapped_column(_enum(Etape, "etape_genie"))
    # « Golfe, zone 1 » : libre, pour regrouper les rencontres d'une phase.
    groupe: Mapped[str | None] = mapped_column(String(80))
    dre_code: Mapped[str | None] = mapped_column(ForeignKey("dre.code", ondelete="RESTRICT"))
    joue_le: Mapped[date | None] = mapped_column(Date)
    club_a_id: Mapped[UUID] = mapped_column(ForeignKey("club.id", ondelete="RESTRICT"))
    club_b_id: Mapped[UUID] = mapped_column(ForeignKey("club.id", ondelete="RESTRICT"))
    points_a: Mapped[int] = mapped_column(SmallInteger)
    points_b: Mapped[int] = mapped_column(SmallInteger)
    gagnant_id: Mapped[UUID] = mapped_column(ForeignKey("club.id", ondelete="RESTRICT"))
    saisie_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))

    __mapper_args__ = {"version_id_col": Suivi.version}  # noqa: RUF012


class Qualification(Base):
    """Un club qualifié pour une étape sans rencontre à l'étape précédente : seul de son groupe, forfait…"""

    __tablename__ = "genie_qualification"
    __table_args__ = (UniqueConstraint("edition_id", "etape", "club_id", name="uq_genie_qualification"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    edition_id: Mapped[UUID] = mapped_column(ForeignKey("genie_edition.id", ondelete="RESTRICT"))
    # L'étape où le club joue, sans avoir joué la précédente.
    etape: Mapped[Etape] = mapped_column(_enum(Etape, "etape_genie_qualification"))
    club_id: Mapped[UUID] = mapped_column(ForeignKey("club.id", ondelete="RESTRICT"))
    dre_code: Mapped[str | None] = mapped_column(ForeignKey("dre.code", ondelete="RESTRICT"))
    motif: Mapped[str] = mapped_column(String(300))
    par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Prime(Base):
    """Un joueur primé : public par son pseudonyme et son établissement, jamais par son nom."""

    __tablename__ = "genie_prime"
    __table_args__ = (
        UniqueConstraint("edition_id", "eleve_id", "distinction", name="uq_genie_prime"),
        CheckConstraint("rang >= 1", name="rang_positif"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    edition_id: Mapped[UUID] = mapped_column(ForeignKey("genie_edition.id", ondelete="RESTRICT"))
    eleve_id: Mapped[UUID] = mapped_column(ForeignKey("utilisateur.id", ondelete="RESTRICT"))
    distinction: Mapped[str] = mapped_column(String(120))
    rang: Mapped[int] = mapped_column(SmallInteger)
    par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
