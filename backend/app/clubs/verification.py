"""Compteur des clubs du tableau de bord. Depuis la spec 053, l'équipe ne valide plus les passations : les encadreurs
désignent le président (`bureau.py`). Le périmètre de DRE d'un collaborateur s'applique à chaque décompte."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.clubs.membres_admin import compter_a_valider, dans_le_perimetre
from app.clubs.models import Club, EtatSignalement, SignalementDesistement


async def compter_en_attente(db: AsyncSession, acces: Acces) -> int:
    """Affiliations (clubs sans encadreur) et désistements à décider, dans le périmètre du collaborateur."""
    desistements = await db.scalar(
        dans_le_perimetre(
            select(func.count())
            .select_from(SignalementDesistement)
            .join(Club, Club.id == SignalementDesistement.club_id)
            .where(SignalementDesistement.etat == EtatSignalement.en_attente),
            acces,
        )
    )
    return (desistements or 0) + await compter_a_valider(db, acces)
