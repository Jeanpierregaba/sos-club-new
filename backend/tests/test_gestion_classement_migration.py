"""Migration de la spec 079 : les places des classés d'aujourd'hui, tous réaffichés et prévenus, et le droit « Points et
classements : modifier » retiré. Partie critique : classements et droits (docs/TESTING.md)."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from sqlalchemy import select, text

from alembic import command
from app.admin.models import Collaborateur, Permission
from app.comptes.models import Utilisateur
from app.notifications.models import Notification
from app.points.models import EtatPlace, PlaceClassement, Semestre
from tests.test_classements import point, semestre  # noqa: F401

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres("actif")]

AVANT = "cbd50bc11bd4"


def configuration() -> Config:
    return Config(Path(__file__).resolve().parents[1] / "alembic.ini")


def test_la_migration_garde_les_classes_reaffiche_et_retire_l_ecriture(
    creer_eleve: Callable[..., Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    semestre: Semestre,  # noqa: F811
) -> None:
    ama = creer_eleve("ama", "Ama", dre="grand-lome")
    kofi = creer_eleve("kofi", "Kofi", dre="grand-lome")
    sans_point = creer_eleve("yao", "Yao", dre="kara")
    point(en_base, ama.id, 100, "ama", semestre_id=semestre.id)
    point(en_base, kofi.id, 60, "kofi", semestre_id=semestre.id)
    chef = creer_collaborateur("chef", droits={("points", "consulter"), ("points", "modifier")})

    command.downgrade(configuration(), AVANT)
    try:
        # Avant la spec 079 : Kofi avait coché « Ne pas apparaître dans les classements publics ».
        en_base(
            lambda db: db.execute(
                text("UPDATE utilisateur SET masquer_des_classements = true WHERE id = :id"), {"id": kofi.id}
            )
        )
    finally:
        command.upgrade(configuration(), "head")

    places = en_base(lambda db: db.scalars(select(PlaceClassement))).all()
    assert {(p.utilisateur_id, p.etat) for p in places if p.utilisateur_id} == {
        (ama.id, EtatPlace.classee),
        (kofi.id, EtatPlace.classee),
    }
    assert all(p.utilisateur_id != sans_point.id for p in places)
    # Seul celui qui avait coché la case est prévenu, et il réapparaît.
    notes = en_base(
        lambda db: db.scalars(select(Notification).where(Notification.type == "classement_reaffiche"))
    ).all()
    assert [n.utilisateur_id for n in notes] == [kofi.id]
    masques = en_base(lambda db: db.scalars(text("SELECT id FROM utilisateur WHERE masquer_des_classements"))).all()
    assert masques == []
    droits = en_base(
        lambda db: db.scalars(
            select(Permission.action)
            .join(Collaborateur, Collaborateur.id == Permission.collaborateur_id)
            .where(Collaborateur.utilisateur_id == chef.id, Permission.module == "points")
        )
    ).all()
    assert [str(d) for d in droits] == ["consulter"]
