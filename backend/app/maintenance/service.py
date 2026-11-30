"""Lecture et écriture de la maintenance (spec 047) et de l'annonce du site officiel (spec 054, preprod seulement),
avec cache mémoire court par processus."""

import time
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.maintenance.models import EtatSite

TTL_CACHE = 5.0


@dataclass
class EtatCache:
    maintenance_active: bool
    annonce_active: bool
    expire_a: float


_cache: EtatCache | None = None


def _lire_cache() -> EtatCache | None:
    if _cache is None or _cache.expire_a <= time.monotonic():
        return None
    return _cache


def _ecrire_cache(etat: EtatSite) -> EtatCache:
    global _cache
    _cache = EtatCache(etat.maintenance_active, etat.annonce_active, time.monotonic() + TTL_CACHE)
    return _cache


def invalider_cache() -> None:
    global _cache
    _cache = None


async def etat_actuel(db: AsyncSession) -> EtatSite:
    etat = await db.scalar(select(EtatSite).where(EtatSite.id == 1))
    if etat is None:
        # Filet de sécurité si la ligne singleton manque (migration incomplète) : on considère le site ouvert.
        return EtatSite(id=1, maintenance_active=False, annonce_active=False)
    return etat


async def _etat_en_cache(db: AsyncSession) -> EtatCache:
    return _lire_cache() or _ecrire_cache(await etat_actuel(db))


async def maintenance_active(db: AsyncSession) -> bool:
    return (await _etat_en_cache(db)).maintenance_active


def annonce_possible() -> bool:
    """L'annonce n'existe que sur la preprod : ailleurs, ce que dit la base n'a aucun effet."""
    return settings.environnement == "preprod"


async def annonce_active(db: AsyncSession) -> bool:
    return annonce_possible() and (await _etat_en_cache(db)).annonce_active


async def etat_verrouille(db: AsyncSession) -> EtatSite:
    """L'état, verrouillé jusqu'à la fin de la transaction : deux bascules simultanées se suivent."""
    etat = await db.scalar(
        select(EtatSite).where(EtatSite.id == 1).with_for_update().execution_options(populate_existing=True)
    )
    # La ligne singleton peut manquer (base de test vidée, restauration partielle) : on la recrée.
    if etat is None:
        etat = EtatSite(id=1, maintenance_active=False, annonce_active=False)
        db.add(etat)
    return etat


async def definir_annonce(db: AsyncSession, active: bool, utilisateur_id: UUID) -> EtatSite:
    etat = await etat_verrouille(db)
    etat.annonce_active = active
    etat.annonce_le = datetime.now(UTC) if active else None
    etat.annonce_par_id = utilisateur_id if active else None
    await db.flush()
    return etat


async def definir_maintenance(db: AsyncSession, active: bool, utilisateur_id: UUID | None) -> EtatSite:
    etat = await etat_verrouille(db)
    etat.maintenance_active = active
    etat.active_le = datetime.now(UTC) if active else None
    etat.active_par_id = utilisateur_id if active else None
    await db.flush()
    return etat
