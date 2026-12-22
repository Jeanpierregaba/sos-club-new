"""Demandes de validation (spec 079, ADR-0024) : une suppression de compte, un départ d'un club, une sortie du
classement ou une baisse de points n'ont d'effet qu'après la décision d'une personne habilitée.

Une demande ne se supprime jamais : décidée, retirée ou devenue sans objet, elle reste dans l'historique.
"""

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Suivi


class TypeDemande(StrEnum):
    suppression = "suppression"
    retrait_affiliation = "retrait_affiliation"
    changement_etablissement = "changement_etablissement"
    sortie_classement = "sortie_classement"
    baisse_points = "baisse_points"


# Au module « Classement », super-administrateur seulement ; les autres se délèguent.
TYPES_CLASSEMENT = (TypeDemande.sortie_classement, TypeDemande.baisse_points)
TYPES_DEPART = (TypeDemande.retrait_affiliation, TypeDemande.changement_etablissement)


class EtatDemande(StrEnum):
    en_cours = "en_cours"
    validee = "validee"
    refusee = "refusee"
    # Retirée par la personne qui l'avait faite.
    annulee = "annulee"
    # Devenue sans objet : la cause a disparu, ou une autre décision a tranché.
    caduque = "caduque"


class Demandeur(StrEnum):
    soi = "soi"
    encadreur = "encadreur"
    equipe = "equipe"
    automatique = "automatique"


class CauseDemande(StrEnum):
    """Pourquoi la demande existe. Jamais montrée au public ni aux autres membres."""

    # Sorties du classement, de la plus forte à la plus légère : la première qui s'applique est retenue.
    compte_efface = "compte_efface"
    suppression_compte = "suppression_compte"
    compte_suspendu = "compte_suspendu"
    encadrant_non_verifie = "encadrant_non_verifie"
    sans_affiliation = "sans_affiliation"
    club_hors_service = "club_hors_service"
    fiche_incomplete = "fiche_incomplete"
    # Baisses de points.
    partage_retire = "partage_retire"
    certificat_revoque = "certificat_revoque"
    finale_corrigee = "finale_corrigee"


def _enum(enum: type[StrEnum], nom: str, longueur: int) -> Enum:
    return Enum(enum, name=nom, native_enum=False, create_constraint=True, length=longueur)


EN_COURS = text("etat = 'en_cours'")


class DemandeValidation(Suivi, Base):
    __tablename__ = "demande_validation"
    __table_args__ = (
        CheckConstraint("num_nonnulls(utilisateur_id, club_id) = 1", name="une_cible"),
        # Un club ne supprime pas de compte et n'a pas d'affiliation.
        CheckConstraint("club_id IS NULL OR type IN ('sortie_classement', 'baisse_points')", name="cible_club"),
        CheckConstraint("(type = 'retrait_affiliation') = (adhesion_id IS NOT NULL)", name="adhesion_du_retrait"),
        CheckConstraint(
            "(type = 'changement_etablissement') = (etablissement_id IS NOT NULL)", name="etablissement_du_changement"
        ),
        CheckConstraint("(type = 'baisse_points') = (mouvement_id IS NOT NULL)", name="mouvement_de_la_baisse"),
        CheckConstraint("(etat = 'en_cours') = (decide_le IS NULL)", name="date_de_fin"),
        CheckConstraint("etat <> 'refusee' OR motif_decision IS NOT NULL", name="motif_du_refus"),
        # Une seule demande en cours par type et par cible, même entre deux requêtes simultanées. Une baisse de points
        # se compte par ligne du registre : une personne peut en avoir plusieurs.
        Index(
            "uq_demande_validation_utilisateur",
            "type",
            "utilisateur_id",
            unique=True,
            postgresql_where=text("etat = 'en_cours' AND utilisateur_id IS NOT NULL AND type <> 'baisse_points'"),
        ),
        Index(
            "uq_demande_validation_club",
            "type",
            "club_id",
            unique=True,
            postgresql_where=text("etat = 'en_cours' AND club_id IS NOT NULL AND type <> 'baisse_points'"),
        ),
        Index("uq_demande_validation_mouvement", "mouvement_id", unique=True, postgresql_where=EN_COURS),
        Index("ix_demande_validation_etat_type_cree_le", "etat", "type", "cree_le"),
        Index("ix_demande_validation_utilisateur_id", "utilisateur_id"),
        Index("ix_demande_validation_adhesion_id", "adhesion_id"),
        # Pour les clés étrangères : la suppression d'un club ou la fusion d'établissements ne parcourt pas la table.
        Index("ix_demande_validation_club_id", "club_id", postgresql_where=text("club_id IS NOT NULL")),
        Index(
            "ix_demande_validation_etablissement_id",
            "etablissement_id",
            postgresql_where=text("etablissement_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    type: Mapped[TypeDemande] = mapped_column(_enum(TypeDemande, "type_demande", 30))
    utilisateur_id: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="CASCADE"))
    club_id: Mapped[UUID | None] = mapped_column(ForeignKey("club.id", ondelete="CASCADE"))
    adhesion_id: Mapped[UUID | None] = mapped_column(ForeignKey("adhesion.id", ondelete="CASCADE"))
    # L'établissement demandé par l'élève (changement d'établissement).
    etablissement_id: Mapped[UUID | None] = mapped_column(ForeignKey("etablissement.id", ondelete="RESTRICT"))
    # La ligne du registre à annuler (baisse de points).
    mouvement_id: Mapped[UUID | None] = mapped_column(ForeignKey("mouvement_points.id", ondelete="RESTRICT"))
    cause: Mapped[CauseDemande | None] = mapped_column(_enum(CauseDemande, "cause_demande", 30))
    motif: Mapped[str | None] = mapped_column(String(500))
    par: Mapped[Demandeur] = mapped_column(_enum(Demandeur, "demandeur", 20))
    # Nul pour une demande ouverte par la synchronisation des places.
    demandeur_id: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    etat: Mapped[EtatDemande] = mapped_column(
        _enum(EtatDemande, "etat_demande", 20), default=EtatDemande.en_cours, server_default=text("'en_cours'")
    )
    decide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decide_par: Mapped[UUID | None] = mapped_column(ForeignKey("utilisateur.id", ondelete="SET NULL"))
    motif_decision: Mapped[str | None] = mapped_column(String(500))
    # L'effet constaté à la décision : rang et points avant, puis après.
    effet: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    __mapper_args__ = {"version_id_col": Suivi.version}  # noqa: RUF012
