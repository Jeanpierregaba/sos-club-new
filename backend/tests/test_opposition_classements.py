"""Opposition (spec 063) : un élève ou un encadreur sort des classements publics, mais garde ses rangs personnels et
compte toujours pour son club. Écrits avant le code."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.comptes.models import Role
from tests.conftest import connecter_admin
from tests.espace_club import connecter
from tests.test_classements import semestre  # noqa: F401
from tests.test_classements_routes import ADMIN, LECTEUR, MOI, PUBLIC, reseau  # noqa: F401

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres("actif")]

CLASSEMENTS = "/api/comptes/classements"


def masquer(navigateur: Any, valeur: bool = True) -> Any:
    return navigateur.patch(CLASSEMENTS, json={"masquer": valeur})


def noms(client: TestClient, **params: Any) -> list[str]:
    return [ligne["nom"] for ligne in client.get(PUBLIC, params=params).json()["lignes"]]


def test_un_eleve_sort_du_classement_public_et_garde_ses_rangs(client: TestClient, reseau: dict[str, Any]) -> None:  # noqa: F811
    ama = connecter(client, "ama")

    reponse = masquer(ama)

    assert reponse.status_code == 200, reponse.text
    assert reponse.json() == {"masquer": True}
    assert noms(client) == ["Yao de Kara", "Kofi Membre"]
    assert "Ama Présidente" not in noms(client, niveau="dre", dre="grand-lome")
    rangs = ama.get(MOI).json()["semestre"]
    assert (rangs["rang_national"], rangs["rang_club"]) == (1, 1)


def test_le_club_garde_les_points_de_lopposant(client: TestClient, reseau: dict[str, Any]) -> None:  # noqa: F811
    avant = client.get(PUBLIC, params={"categorie": "clubs"}).json()["lignes"]
    masquer(connecter(client, "ama"))

    assert client.get(PUBLIC, params={"categorie": "clubs"}).json()["lignes"] == avant


def test_revenir_dans_le_classement(client: TestClient, reseau: dict[str, Any]) -> None:  # noqa: F811
    ama = connecter(client, "ama")
    masquer(ama)

    assert masquer(ama, False).json() == {"masquer": False}
    assert noms(client)[0] == "Ama Présidente"


def test_un_encadreur_sort_aussi_du_classement(client: TestClient, reseau: dict[str, Any]) -> None:  # noqa: F811
    masquer(connecter(client, "prof"))

    assert noms(client, categorie="encadreurs") == []


def test_lequipe_voit_toujours_tout_le_classement(
    client: TestClient,
    reseau: dict[str, Any],  # noqa: F811
    creer_collaborateur: Any,
) -> None:
    masquer(connecter(client, "ama"))
    creer_collaborateur("lecteur", droits=LECTEUR, double_auth=True)
    connecter_admin(client, "lecteur")

    assert "Ama Présidente" in [ligne["nom"] for ligne in client.get(ADMIN).json()["lignes"]]


def test_un_visiteur_na_pas_de_classement(client: TestClient, creer_utilisateur: Any) -> None:
    from datetime import UTC, datetime

    creer_utilisateur("v.curieux", Role.visiteur, email="awa@exemple.tg", email_confirme_le=datetime.now(UTC))

    assert masquer(connecter(client, "v.curieux")).status_code == 403
