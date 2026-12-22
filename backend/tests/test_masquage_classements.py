"""Masquage (specs 063 et 079) : une personne masquée par un super-administrateur sort des classements publics, mais
garde ses rangs personnels et compte toujours pour son club. La case d'opposition n'existe plus : on s'oppose par écrit."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.comptes.models import Utilisateur
from tests.conftest import connecter_admin
from tests.espace_club import connecter
from tests.test_classements import semestre  # noqa: F401
from tests.test_classements_routes import ADMIN, LECTEUR, MOI, PUBLIC, reseau  # noqa: F401

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres("actif")]

CLASSEMENTS = "/api/comptes/classements"


def masquer(en_base: Callable[..., Any], identifiant: str, valeur: bool = True) -> None:
    """Ce que fera le geste du super-administrateur au module « Classement »."""
    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.identifiant == identifiant).values(masquer_des_classements=valeur)
        )
    )


def noms(client: TestClient, **params: Any) -> list[str]:
    return [ligne["nom"] for ligne in client.get(PUBLIC, params=params).json()["lignes"]]


def test_la_case_d_opposition_n_existe_plus(client: TestClient, reseau: dict[str, Any]) -> None:  # noqa: F811
    assert connecter(client, "ama").patch(CLASSEMENTS, json={"masquer": True}).status_code == 404
    assert "masquer_des_classements" not in connecter(client, "prof").get("/api/comptes/moi").json()


def test_un_eleve_masque_sort_du_classement_public_et_garde_ses_rangs(
    client: TestClient,
    reseau: dict[str, Any],  # noqa: F811
    en_base: Callable[..., Any],
) -> None:
    masquer(en_base, "ama")

    assert noms(client) == ["Yao de Kara", "Kofi Membre"]
    assert "Ama Présidente" not in noms(client, niveau="dre", dre="grand-lome")
    rangs = connecter(client, "ama").get(MOI).json()["semestre"]
    assert (rangs["rang_national"], rangs["rang_club"]) == (1, 1)


def test_le_club_garde_les_points_de_la_personne_masquee(
    client: TestClient,
    reseau: dict[str, Any],  # noqa: F811
    en_base: Callable[..., Any],
) -> None:
    avant = client.get(PUBLIC, params={"categorie": "clubs"}).json()["lignes"]
    masquer(en_base, "ama")

    assert client.get(PUBLIC, params={"categorie": "clubs"}).json()["lignes"] == avant


def test_reafficher(client: TestClient, reseau: dict[str, Any], en_base: Callable[..., Any]) -> None:  # noqa: F811
    masquer(en_base, "ama")
    masquer(en_base, "ama", False)

    assert noms(client)[0] == "Ama Présidente"


def test_un_encadreur_masque_sort_aussi_du_classement(
    client: TestClient,
    reseau: dict[str, Any],  # noqa: F811
    en_base: Callable[..., Any],
) -> None:
    masquer(en_base, "prof")

    assert noms(client, categorie="encadreurs") == []


def test_lequipe_voit_toujours_tout_le_classement(
    client: TestClient,
    reseau: dict[str, Any],  # noqa: F811
    creer_collaborateur: Any,
    en_base: Callable[..., Any],
) -> None:
    masquer(en_base, "ama")
    creer_collaborateur("lecteur", droits=LECTEUR, double_auth=True)
    connecter_admin(client, "lecteur")

    assert "Ama Présidente" in [ligne["nom"] for ligne in client.get(ADMIN).json()["lignes"]]
