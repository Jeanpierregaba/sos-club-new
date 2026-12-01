"""Les rapports d'activité classés par axe (spec 056). L'axe vit dans les données de chaque version : chacun voit celui
de la version qu'il a le droit de lire. Aucun droit ici : le service fournit ce que la personne peut voir."""

from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.moderation.models import Contenu, EtatContenu, VersionContenu
from app.points.models import AnneeAcademique
from app.points.service import aujourd_hui
from app.rapports.models import ModeleRapport, Rapport
from app.rapports.schemas import AxeRapport, CarteAxe
from app.referentiel.models import Axe


def champ_vu(cle: str, lecteur_id: UUID | None = None) -> ColumnElement[str | None]:
    """Un champ de la dernière version soumise, ou de la dernière version si le lecteur est l'auteur du rapport."""
    visible: ColumnElement[bool] = VersionContenu.soumise_le.is_not(None)
    if lecteur_id is not None:
        visible = or_(visible, Contenu.auteur_id == lecteur_id)
    return (
        select(VersionContenu.donnees[cle].astext)
        .where(VersionContenu.contenu_id == Contenu.id, visible)
        .order_by(VersionContenu.numero.desc())
        .limit(1)
        .correlate(Contenu)
        .scalar_subquery()
    )


async def tous(db: AsyncSession) -> dict[str, Axe]:
    """Tous les axes, fermés compris, dans l'ordre du référentiel."""
    return {a.code: a for a in (await db.scalars(select(Axe).order_by(Axe.ordre, Axe.code))).all()}


def axe_de(donnees: dict[str, Any], axes: dict[str, Axe]) -> AxeRapport | None:
    axe = axes.get(str(donnees.get("axe_code") or ""))
    return AxeRapport(code=axe.code, libelle=axe.libelle) if axe else None


async def _compteurs(db: AsyncSession, club_id: UUID) -> dict[str, tuple[int, int]]:
    """(soumis, approuvés) du club par axe, d'après la dernière version soumise, sur la dernière année académique
    commencée. Brouillons, refusés et doublons ne comptent pas."""
    annee = await db.scalar(
        select(AnneeAcademique)
        .where(AnneeAcademique.debut <= aujourd_hui())
        .order_by(AnneeAcademique.debut.desc())
        .limit(1)
    )
    if annee is None:
        return {}
    # Les dates des versions sont écrites AAAA-MM-JJ : leur ordre de texte est celui des jours.
    lignes = await db.execute(
        select(champ_vu("axe_code"), champ_vu("date_activite"), Contenu.etat)
        .join(Rapport, Rapport.contenu_id == Contenu.id)
        .where(
            Rapport.club_id == club_id,
            Rapport.modele == ModeleRapport.activite,
            Rapport.reference.is_not(None),
            Rapport.doublon_de_id.is_(None),
            Contenu.etat.in_((EtatContenu.en_attente, EtatContenu.a_corriger, EtatContenu.publie)),
        )
    )
    total: dict[str, tuple[int, int]] = {}
    for code, jour, etat in lignes.all():
        if code and jour and annee.debut.isoformat() <= jour <= annee.fin.isoformat():
            soumis, approuves = total.get(code, (0, 0))
            approuve = etat is EtatContenu.publie
            total[code] = (soumis + (not approuve), approuves + approuve)
    return total


async def cartes(
    db: AsyncSession, lecteur_id: UUID, club_id: UUID | None, visibles: ColumnElement[bool]
) -> list[CarteAxe]:
    """Une carte par axe actif, et par axe fermé où la personne voit encore un rapport. Sans club en service, pas de
    compteur."""
    compteurs = await _compteurs(db, club_id) if club_id is not None else {}
    axes = await tous(db)
    utilises: set[str | None] = set()
    if any(not a.actif for a in axes.values()):
        utilises = set(
            (
                await db.scalars(
                    select(champ_vu("axe_code", lecteur_id))
                    .select_from(Contenu)
                    .join(Rapport, Rapport.contenu_id == Contenu.id)
                    .where(visibles, Rapport.modele == ModeleRapport.activite)
                )
            ).all()
        )
    resultat = []
    for axe in axes.values():
        if not axe.actif and axe.code not in utilises:
            continue
        soumis, approuves = compteurs.get(axe.code, (0, 0))
        resultat.append(
            CarteAxe(
                code=axe.code,
                libelle=axe.libelle,
                description=axe.description,
                ouvert=axe.actif,
                soumis=soumis if club_id is not None else None,
                approuves=approuves if club_id is not None else None,
            )
        )
    return resultat
