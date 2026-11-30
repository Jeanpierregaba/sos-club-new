"""Migration des partages en service (spec 044) : aller-retour, sans toucher aux montants."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from app.points.models import LigneBareme

AVANT = "8d2f4b6a91c3"
CODES = ("eleve.partage", "eleve.republication", "encadreur.partage", "encadreur.republication")


def lire(en_base: Callable[..., Any]) -> dict[str, tuple[bool, int]]:
    async def _lire(db: AsyncSession) -> dict[str, tuple[bool, int]]:
        lignes = await db.scalars(select(LigneBareme).where(LigneBareme.code.in_(CODES)))
        return {ligne.code: (ligne.en_service, ligne.montant) for ligne in lignes}

    return en_base(_lire)


def test_la_migration_met_les_partages_en_service(en_base: Callable[..., Any]) -> None:
    configuration = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    au_depart = lire(en_base)
    assert set(au_depart) == set(CODES)
    assert all(en_service for en_service, _ in au_depart.values())

    command.downgrade(configuration, AVANT)
    try:
        assert lire(en_base) == {code: (False, montant) for code, (_, montant) in au_depart.items()}
    finally:
        command.upgrade(configuration, "head")

    assert lire(en_base) == au_depart
