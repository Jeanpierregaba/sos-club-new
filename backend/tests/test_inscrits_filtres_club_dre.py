"""Annuaire des inscrits filtré par DRE et par club : la DRE de l'établissement, les membres actifs du club."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.clubs.models import EtatAdhesion
from tests.activation import ajouter_eleves, ajouter_encadreur, club_id_de
from tests.conftest import connecter_admin, etablissement_de

INSCRITS = "/api/admin/inscrits"
EXPORTS = "/api/admin/exports"

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def lome(en_base: Callable[..., Any]) -> Any:
    return etablissement_de(en_base, "grand-lome")


@pytest.fixture
def kara(en_base: Callable[..., Any]) -> Any:
    return etablissement_de(en_base, "kara")


@pytest.fixture
def chef(client: TestClient, creer_collaborateur: Callable[..., Any]) -> None:
    creer_collaborateur("chef", super_admin=True, double_auth=True)
    connecter_admin(client)


def ids(reponse: Any) -> set[str]:
    assert reponse.status_code == 200, reponse.text
    return {i["id"] for i in reponse.json()["inscrits"]}


def test_le_filtre_dre_garde_eleves_et_encadrants_de_ses_etablissements(
    client: TestClient, en_base: Callable[..., Any], chef: None, lome: Any, kara: Any
) -> None:
    eleves_lome = ajouter_eleves(en_base, lome, 2)
    encadrant_lome = ajouter_encadreur(en_base, lome)
    eleves_kara = ajouter_eleves(en_base, kara, 1)

    trouves = ids(client.get(INSCRITS, params={"dre": "grand-lome"}))

    assert trouves == {str(i) for i in [*eleves_lome, encadrant_lome]}
    assert str(eleves_kara[0]) in ids(client.get(INSCRITS, params={"dre": "kara"}))
    # Un code inconnu ne montre personne, sans erreur.
    assert ids(client.get(INSCRITS, params={"dre": "inconnue"})) == set()


def test_le_filtre_club_garde_seulement_les_membres_actifs(
    client: TestClient, en_base: Callable[..., Any], chef: None, lome: Any, kara: Any
) -> None:
    actifs = ajouter_eleves(en_base, lome, 2)
    en_attente = ajouter_eleves(en_base, lome, 1, etat=EtatAdhesion.en_attente_validation)
    encadrant = ajouter_encadreur(en_base, lome)
    non_rattache = ajouter_encadreur(en_base, lome, rattache=False)
    ailleurs = ajouter_eleves(en_base, kara, 1)
    club = club_id_de(en_base, lome)

    trouves = ids(client.get(INSCRITS, params={"club_id": str(club)}))

    assert trouves == {str(i) for i in [*actifs, encadrant]}
    assert not {str(en_attente[0]), str(non_rattache), str(ailleurs[0])} & trouves
    # Les deux filtres se cumulent : un club de Lomé dans la DRE de Kara ne montre personne.
    assert ids(client.get(INSCRITS, params={"club_id": str(club), "dre": "kara"})) == set()


def test_la_liste_des_clubs_d_une_dre(
    client: TestClient, en_base: Callable[..., Any], chef: None, lome: Any, kara: Any
) -> None:
    ajouter_eleves(en_base, lome, 1)
    ajouter_eleves(en_base, kara, 1)

    clubs = client.get(f"{INSCRITS}/clubs", params={"dre": "grand-lome"}).json()

    assert [c["id"] for c in clubs] == [str(club_id_de(en_base, lome))]
    assert clubs[0]["etablissement"]


def test_l_export_respecte_le_filtre_dre(
    client: TestClient, en_base: Callable[..., Any], chef: None, lome: Any, kara: Any
) -> None:
    ajouter_eleves(en_base, lome, 2)
    ajouter_eleves(en_base, kara, 3)

    apercu = client.post(
        f"{EXPORTS}/apercu", json={"type": "agrege", "format": "csv", "filtres": {"dre": "kara"}}
    ).json()

    assert apercu["nb_lignes"] == 3


def test_sans_le_droit_de_consulter_les_inscrits_la_liste_des_clubs_est_refusee(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    creer_collaborateur("lecteur", droits={("tableau_de_bord", "consulter")}, double_auth=True)
    connecter_admin(client, "lecteur")

    assert client.get(f"{INSCRITS}/clubs", params={"dre": "kara"}).status_code == 403
    assert client.get(INSCRITS, params={"dre": "kara"}).status_code == 403


ANALYSTE_DRE = {("tableau_de_bord", "consulter"), ("statistiques", "consulter"), ("statistiques", "exporter")}


def test_un_collaborateur_de_dre_ne_compte_que_dans_sa_dre(
    client: TestClient, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any], lome: Any, kara: Any
) -> None:
    ajouter_eleves(en_base, lome, 2)
    ajouter_eleves(en_base, kara, 3)
    club_lome, club_kara = club_id_de(en_base, lome), club_id_de(en_base, kara)
    creer_collaborateur("analyste.kara", droits=ANALYSTE_DRE, perimetre_dre="kara")
    connecter_admin(client, "analyste.kara")

    def apercu(filtres: dict[str, str]) -> Any:
        return client.post(f"{EXPORTS}/apercu", json={"type": "agrege", "format": "csv", "filtres": filtres})

    # Sa DRE et un club de sa DRE : il compte.
    assert apercu({"dre": "kara"}).json()["nb_lignes"] == 3
    assert apercu({"club_id": str(club_kara)}).json()["nb_lignes"] == 3
    # Une autre DRE, ou un club d'ailleurs : refusé, à l'aperçu comme à la création, sans rien révéler.
    for filtres in ({"dre": "grand-lome"}, {"club_id": str(club_lome)}, {"dre": "kara", "club_id": str(club_lome)}):
        refus = apercu(filtres)
        assert refus.status_code == 403, refus.text
        assert "périmètre" in refus.json()["detail"]
        cree = client.post(EXPORTS, json={"type": "agrege", "format": "csv", "finalite": "Bilan", "filtres": filtres})
        assert cree.status_code == 403
