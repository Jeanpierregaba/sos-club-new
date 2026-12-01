"""Migration des descriptions de quiz : le numéro de spec disparaît pour les joueurs, le retour arrière le remet."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from tests.quiz import creer_quiz
from tests.test_ouverture_migration import configuration

AVANT = "c17a5e90d3b8"
DONNEES = Path(__file__).resolve().parents[1] / "alembic" / "donnees"
BANQUE = json.loads((DONNEES / "banque_officielle.json").read_text(encoding="utf-8"))
CENT = json.loads((DONNEES / "jeux_100.json").read_text(encoding="utf-8"))
# Les trois formes de description que les migrations 049 et 050 ont écrites.
GELEES = [e["description"] for e in (BANQUE["jeux"][0], BANQUE["certification"][0], CENT[0])]
# Réécrites par l'équipe : elles ressemblent aux autres, mais ne changent pas.
REECRITES = ["Banque officielle des Clubs Santé : révisions (spec 049).", "Quiz du trimestre (spec 050)."]


def sans_repere(description: str) -> str:
    return description.replace(" (spec 049)", "").replace(" (spec 050)", "")


def _decrire(en_base: Callable[..., Any], ids: list[UUID], descriptions: list[str]) -> None:
    async def ecrire(db: AsyncSession) -> None:
        for quiz_id, description in zip(ids, descriptions, strict=True):
            await db.execute(text("UPDATE quiz SET description = :d WHERE id = :i"), {"d": description, "i": quiz_id})
        await db.commit()

    en_base(ecrire)


def _lire(en_base: Callable[..., Any], ids: list[UUID]) -> list[tuple[str, int]]:
    async def lire(db: AsyncSession) -> list[tuple[str, int]]:
        lignes = {i: (d, v) for i, d, v in (await db.execute(text("SELECT id, description, version FROM quiz"))).all()}
        return [lignes[i] for i in ids]

    return en_base(lire)


def test_le_numero_de_spec_ne_se_montre_plus(en_base: Callable[..., Any]) -> None:
    # Créés avant le retour arrière : le modèle actuel ne s'insère pas toujours dans les tables d'alors.
    banque = [creer_quiz(en_base, questions=1).id for _ in GELEES]
    reecrits = [creer_quiz(en_base, questions=1).id for _ in REECRITES]

    command.downgrade(configuration(), AVANT)
    try:
        _decrire(en_base, banque, GELEES)
        _decrire(en_base, reecrits, REECRITES)
        versions = [v for _, v in _lire(en_base, banque)]
        reecrits_avant = _lire(en_base, reecrits)
    finally:
        command.upgrade(configuration(), "head")

    # La version suit toute écriture, comme dans les migrations précédentes.
    assert _lire(en_base, banque) == [(sans_repere(d), v + 1) for d, v in zip(GELEES, versions, strict=True)]
    assert _lire(en_base, reecrits) == reecrits_avant

    # Les migrations 049 et 050 retrouvent leurs quiz au retour arrière.
    command.downgrade(configuration(), AVANT)
    try:
        assert [d for d, _ in _lire(en_base, banque)] == GELEES
        assert _lire(en_base, reecrits) == reecrits_avant
    finally:
        command.upgrade(configuration(), "head")


def test_le_retour_arriere_ne_depasse_pas_la_colonne(en_base: Callable[..., Any]) -> None:
    longue = "Banque officielle des Clubs Santé · ".ljust(300, "x")
    ids = [creer_quiz(en_base, questions=1).id]
    _decrire(en_base, ids, [longue])

    command.downgrade(configuration(), AVANT)
    try:
        [(description, _)] = _lire(en_base, ids)
        assert len(description) == 300
        assert description.startswith("Banque officielle des Clubs Santé (spec 049) · xxx")
    finally:
        command.upgrade(configuration(), "head")


def test_aucune_description_gelee_n_echappe_a_la_migration() -> None:
    prefixes = (
        "Banque officielle des Clubs Santé (spec 049) · ",
        "Banque officielle des Clubs Santé, 100 quiz (spec 050) · ",
    )
    for entree in [*BANQUE["jeux"], *BANQUE["certification"], *CENT]:
        assert entree["description"].startswith(prefixes)
        assert "spec" not in sans_repere(entree["description"])
