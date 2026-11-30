"""Le statut d'un élève (spec 053, ADR-0016) : calculé à chaque lecture, jamais stocké.

Les conditions sont écrites une seule fois, en SQL : elles servent à une personne (`droits`) comme à un classement
entier. Tout accès d'un élève au jeu, aux points ou au classement passe par ce module.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, and_, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, aliased

from app.clubs import activation
from app.clubs.models import CLUB_VIVANT, Adhesion, Club, EtatAdhesion
from app.comptes.models import Role, Utilisateur
from app.eleves.models import Eleve, FicheEleve
from app.quiz.models import PARCOURS_JEUX, Quiz, TentativeQuiz

# Un élève non membre joue à 3 quiz différents au total, comme un joueur sans compte.
QUIZ_SANS_CLUB = 3

MESSAGE_FICHE = "Ton compte est restreint : complète ta fiche d'adhésion dans ton espace pour retrouver les jeux."
MESSAGE_NON_MEMBRE = (
    "La certification est réservée aux membres des clubs : demande à un encadreur de ton club de valider ton adhésion."
)
MESSAGE_LIMITE = (
    f"Tu as joué tes {QUIZ_SANS_CLUB} quiz. Pour continuer, demande à un encadreur de ton club de valider ton adhésion."
)

Colonne = InstrumentedAttribute[UUID] | ColumnElement[UUID]


def restreint_sql(utilisateur_id: Colonne) -> ColumnElement[bool]:
    """Fiche d'adhésion incomplète après la date limite. Un ancien élève n'est jamais visé."""
    eleve, fiche, compte = aliased(Eleve), aliased(FicheEleve), aliased(Utilisateur)
    return exists(
        select(eleve.utilisateur_id)
        .join(compte, compte.id == eleve.utilisateur_id)
        .outerjoin(fiche, fiche.utilisateur_id == eleve.utilisateur_id)
        .where(
            eleve.utilisateur_id == utilisateur_id,
            eleve.fiche_avant_le <= func.now(),
            fiche.complete_le.is_(None),
            compte.ancien_eleve_le.is_(None),
        )
        .correlate_except(eleve, fiche, compte)
    )


def _adhesion_sql(utilisateur_id: Colonne, *du_club: ColumnElement[bool]) -> ColumnElement[bool]:
    adhesion = aliased(Adhesion)
    return exists(
        select(adhesion.id)
        .join(Club, Club.id == adhesion.club_id)
        .where(adhesion.eleve_id == utilisateur_id, adhesion.etat == EtatAdhesion.active, *du_club)
        .correlate_except(adhesion, Club)
    )


def membre_sql(utilisateur_id: Colonne) -> ColumnElement[bool]:
    """Adhésion validée dans un club qui existe, quel que soit son statut."""
    return _adhesion_sql(utilisateur_id, Club.etat.in_(CLUB_VIVANT))


def classable_sql(utilisateur_id: Colonne) -> ColumnElement[bool]:
    """Au classement officiel : membre d'un club en service (actif, ou en régularisation dans son délai), compte non
    restreint."""
    return and_(_adhesion_sql(utilisateur_id, activation.en_service()), ~restreint_sql(utilisateur_id))


@dataclass(frozen=True)
class Droits:
    restreint: bool
    membre: bool
    fiche_avant_le: datetime | None = None

    @property
    def gagne(self) -> bool:
        return self.membre and not self.restreint


# Un encadreur, un visiteur, un ancien élève : ces règles ne les concernent pas.
NON_CONCERNE = Droits(restreint=False, membre=True)


async def droits(db: AsyncSession, utilisateur: Utilisateur) -> Droits:
    if utilisateur.role is not Role.eleve or utilisateur.ancien_eleve_le is not None:
        return NON_CONCERNE
    ligne = (
        await db.execute(
            select(restreint_sql(Utilisateur.id), membre_sql(Utilisateur.id), Eleve.fiche_avant_le)
            .select_from(Utilisateur)
            .outerjoin(Eleve, Eleve.utilisateur_id == Utilisateur.id)
            .where(Utilisateur.id == utilisateur.id)
        )
    ).one()
    return Droits(restreint=ligne[0], membre=ligne[1], fiche_avant_le=ligne[2])


def refus_fiche() -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, MESSAGE_FICHE, headers={"X-Raison": "fiche-incomplete"})


def refus_non_membre() -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, MESSAGE_NON_MEMBRE, headers={"X-Raison": "non-membre"})


def refus_limite() -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, MESSAGE_LIMITE, headers={"X-Raison": "limite-quiz"})


async def quiz_restants(db: AsyncSession, utilisateur_id: UUID, *, sauf: UUID | None = None) -> int:
    """Les quiz différents qu'un élève non membre peut encore lancer. `sauf` : un quiz déjà joué ne recompte pas."""
    joues = set(
        await db.scalars(
            select(TentativeQuiz.quiz_id)
            .join(Quiz, Quiz.id == TentativeQuiz.quiz_id)
            .where(
                TentativeQuiz.joueur_id == utilisateur_id,
                TentativeQuiz.essai.is_(False),
                Quiz.parcours == PARCOURS_JEUX,
            )
            .distinct()
        )
    )
    if sauf in joues:
        return 1
    return max(0, QUIZ_SANS_CLUB - len(joues))


async def restants_affiches(db: AsyncSession, utilisateur: Utilisateur) -> int | None:
    """Pour l'affichage : None pour qui n'a pas de limite."""
    if (await droits(db, utilisateur)).membre:
        return None
    return await quiz_restants(db, utilisateur.id)
