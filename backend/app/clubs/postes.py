"""Les 21 postes du bureau d'un club et leurs intitulés (spec 072, ADR-0016).

Le président (`club.president_id`) et 20 postes attribués par les encadrants. L'intitulé s'accorde au sexe de l'élève,
lu sur sa fiche d'adhésion : seul l'accord sort de l'API, jamais le sexe. Un poste libre, ou un sexe non renseigné,
prend la forme « Président/e ». Un coordonnateur porte le numéro et le nom de son axe, pris dans le référentiel par
son ordre.
"""

from enum import StrEnum
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clubs.models import Adhesion, Club, Poste, PosteBureau
from app.comptes.models import Sexe
from app.eleves.models import FicheEleve
from app.referentiel.models import Axe

NB_AXES = 7


class Groupe(StrEnum):
    direction = "direction"
    coordination = "coordination"
    conseil = "conseil"


# Masculin, féminin, forme inclusive.
type Formes = tuple[str, str, str]

PRESIDENT: Formes = ("Président", "Présidente", "Président/e")
_FORMES: dict[Poste, Formes] = {
    Poste.vice_president: ("Vice-président", "Vice-présidente", "Vice-président/e"),
    Poste.secretaire_general: ("Secrétaire général", "Secrétaire générale", "Secrétaire général/e"),
    Poste.secretaire_general_adjoint: (
        "Secrétaire général adjoint", "Secrétaire générale adjointe", "Secrétaire général/e adjoint/e",
    ),
    Poste.tresorier_general: ("Trésorier général", "Trésorière générale", "Trésorier/e général/e"),
    Poste.tresorier_general_adjoint: (
        "Trésorier général adjoint", "Trésorière générale adjointe", "Trésorier/e général/e adjoint/e",
    ),
    Poste.conseiller: ("Conseiller", "Conseillère", "Conseiller/e"),
    # Anciens postes (spec 053) : retirés par la spec 072, gardés pour l'historique.
    Poste.communication: ("Chargé de communication", "Chargée de communication", "Chargé/e de communication"),
    Poste.organisation: ("Chargé de l'organisation", "Chargée de l'organisation", "Chargé/e de l'organisation"),
}  # fmt: skip
_COORDONNATEUR: Formes = ("Coordonnateur", "Coordonnatrice", "Coordonnateur/trice")
_COORDONNATEUR_ADJOINT: Formes = ("Coordonnateur adjoint", "Coordonnatrice adjointe", "Coordonnateur/trice adjoint/e")

DIRECTION = [
    Poste.vice_president,
    Poste.secretaire_general,
    Poste.secretaire_general_adjoint,
    Poste.tresorier_general,
    Poste.tresorier_general_adjoint,
]
COORDINATION = [
    Poste(f"{role}_axe_{n}") for n in range(1, NB_AXES + 1) for role in ("coordonnateur", "coordonnateur_adjoint")
]
# Les 20 postes qu'un encadrant attribue, dans l'ordre du bureau.
ATTRIBUABLES = [*DIRECTION, *COORDINATION, Poste.conseiller]
ANCIENS = frozenset({Poste.communication, Poste.organisation})


def groupe(poste: Poste) -> Groupe:
    if poste in DIRECTION:
        return Groupe.direction
    return Groupe.coordination if poste in COORDINATION else Groupe.conseil


def rang(poste: Poste | None) -> int:
    """0 pour le président (`None`), puis l'ordre du bureau ; un ancien poste passe en dernier."""
    if poste is None:
        return 0
    return ATTRIBUABLES.index(poste) + 1 if poste in ATTRIBUABLES else len(ATTRIBUABLES) + 1


def axe_du_poste(poste: Poste) -> int | None:
    _, separateur, numero = poste.value.rpartition("_axe_")
    return int(numero) if separateur else None


def _accorder(formes: Formes, sexe: Sexe | None) -> str:
    if sexe is Sexe.masculin:
        return formes[0]
    return formes[1] if sexe is Sexe.feminin else formes[2]


def intitule(poste: Poste | None, sexe: Sexe | None, axes: dict[int, str]) -> str:
    """L'intitulé du poste (`None` : le président), accordé ; `axes` associe l'ordre d'un axe à son nom."""
    if poste is None:
        return _accorder(PRESIDENT, sexe)
    numero = axe_du_poste(poste)
    if numero is None:
        return _accorder(_FORMES[poste], sexe)
    role = _accorder(_COORDONNATEUR_ADJOINT if "adjoint" in poste.value else _COORDONNATEUR, sexe)
    nom = axes.get(numero)
    return f"{role} Axe {numero} · {nom}" if nom else f"{role} Axe {numero}"


def en_phrase(texte: str) -> str:
    """« Trésorière générale » devient « trésorière générale », pour « Tu es … de <club> »."""
    return texte[:1].lower() + texte[1:]


async def noms_des_axes(db: AsyncSession) -> dict[int, str]:
    """Les axes actifs, par ordre : un axe désactivé ou absent laisse « Axe N » sans nom."""
    lignes = await db.execute(select(Axe.ordre, Axe.libelle).where(Axe.actif).order_by(Axe.ordre, Axe.code.desc()))
    return {ordre: libelle for ordre, libelle in lignes.all()}


async def sexe_de(db: AsyncSession, eleve_id: UUID) -> Sexe | None:
    return await db.scalar(select(FicheEleve.sexe).where(FicheEleve.utilisateur_id == eleve_id))


class PlaceAuBureau(NamedTuple):
    poste: Poste | None  # None : le président
    rang: int
    intitule: str


async def du_club(db: AsyncSession, club: Club) -> dict[UUID, PlaceAuBureau]:
    """Le bureau en cours, par élève : son poste, son rang et son intitulé accordé. Le président compris."""
    lignes = await db.execute(
        select(Adhesion.eleve_id, PosteBureau.poste, FicheEleve.sexe)
        .join(Adhesion, Adhesion.id == PosteBureau.adhesion_id)
        .outerjoin(FicheEleve, FicheEleve.utilisateur_id == Adhesion.eleve_id)
        .where(PosteBureau.club_id == club.id, PosteBureau.retire_le.is_(None))
    )
    axes = await noms_des_axes(db)
    bureau = {
        eleve_id: PlaceAuBureau(poste, rang(poste), intitule(poste, sexe, axes))
        for eleve_id, poste, sexe in lignes.all()
    }
    if club.president_id is not None:
        bureau[club.president_id] = PlaceAuBureau(None, 0, intitule(None, await sexe_de(db, club.president_id), axes))
    return bureau
