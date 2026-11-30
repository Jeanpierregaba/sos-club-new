"""Confirmation des affiliations en lot par l'équipe (spec 020, revue par la spec 033) : périmètre DRE, résultat par
élément, compteur du tableau de bord."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.clubs.membres_admin import A_UN_ENCADREUR
from app.clubs.models import Adhesion, EtatAdhesion
from app.comptes.models import Utilisateur
from app.eleves.models import Eleve
from tests.conftest import VERIFICATION_CLUBS, connecter_admin, etablissement_de
from tests.espace_club import rattacher

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def club(creer_eleve: Callable[..., Utilisateur], creer_club: Callable[..., Any]) -> Any:
    """Un club de la DRE Grand Lomé."""
    return creer_club(creer_eleve("president", "Le Président"))


@pytest.fixture
def autre_club(creer_eleve: Callable[..., Utilisateur], creer_club: Callable[..., Any]) -> Any:
    return creer_club(creer_eleve("president.kara", "Présidente de Kara", dre="kara"), nom="Club de Kara")


def confirmee(en_base: Callable[..., Any], eleve: Utilisateur, club: Any) -> Adhesion:
    """Une affiliation à confirmer : un encadreur du club ou l'équipe la décide (spec 033)."""

    async def inserer(db: AsyncSession) -> Adhesion:
        adhesion = Adhesion(eleve_id=eleve.id, club_id=club.id, etat=EtatAdhesion.en_attente_validation)
        db.add(adhesion)
        return adhesion

    return en_base(inserer)


@pytest.fixture
def collaborateur_dre(client: TestClient, creer_collaborateur: Callable[..., Any]) -> Callable[[str], TestClient]:
    """Connecte un collaborateur de la DRE demandée, avec les droits du module clubs."""

    def connecter(dre: str) -> TestClient:
        creer_collaborateur(f"dre.{dre}", droits=VERIFICATION_CLUBS, perimetre_dre=dre, double_auth=True)
        connecter_admin(client, f"dre.{dre}")
        return client

    return connecter


def lot(*lignes: Any) -> dict[str, Any]:
    return {"elements": [{"id": str(ligne.id), "version": ligne.version} for ligne in lignes]}


# Affiliations -----------------------------------------------------------------------------------------------


def test_la_file_ne_montre_que_les_affiliations_du_perimetre(
    collaborateur_dre: Callable[[str], TestClient],
    club: Any,
    autre_club: Any,
    creer_eleve: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    confirmee(en_base, creer_eleve("kofi", "Kofi", etablissement_id=club.etablissement_id), club)
    confirmee(en_base, creer_eleve("ama", "Ama de Kara", etablissement_id=autre_club.etablissement_id), autre_club)
    client = collaborateur_dre("grand-lome")

    reponse = client.get("/api/admin/clubs/affiliations")

    assert reponse.status_code == 200
    assert reponse.json()["total"] == 1
    assert [d["pseudonyme"] for d in reponse.json()["demandes"]] == ["Kofi"]


def test_un_lot_valide_les_demandes_et_signale_celle_qui_echoue(
    verificateur_clubs: TestClient,
    club: Any,
    creer_eleve: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    kofi = confirmee(en_base, creer_eleve("kofi", "Kofi", etablissement_id=club.etablissement_id), club)
    ama = confirmee(en_base, creer_eleve("ama", "Ama", etablissement_id=club.etablissement_id), club)
    corps = lot(kofi, ama)
    corps["elements"][1]["version"] = ama.version + 1  # un autre collaborateur est passé par là

    reponse = verificateur_clubs.post("/api/admin/clubs/affiliations/valider", json=corps)

    assert reponse.status_code == 200
    assert reponse.json()["reussies"] == [str(kofi.id)]
    assert [(e["id"], e["message"]) for e in reponse.json()["echecs"]] == [
        (str(ama.id), "Cette demande a déjà été traitée : recharge la page.")
    ]
    assert en_base(lambda db: db.get(Adhesion, kofi.id)).etat is EtatAdhesion.active
    assert en_base(lambda db: db.get(Adhesion, ama.id)).etat is EtatAdhesion.en_attente_validation


def test_une_demande_hors_du_perimetre_est_introuvable(
    collaborateur_dre: Callable[[str], TestClient],
    club: Any,
    creer_eleve: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    kofi = confirmee(en_base, creer_eleve("kofi", "Kofi", etablissement_id=club.etablissement_id), club)
    client = collaborateur_dre("kara")

    reponse = client.post("/api/admin/clubs/affiliations/valider", json=lot(kofi))

    assert reponse.json() == {
        "reussies": [],
        "echecs": [{"id": str(kofi.id), "message": "Cette demande est introuvable."}],
    }
    assert en_base(lambda db: db.get(Adhesion, kofi.id)).etat is EtatAdhesion.en_attente_validation


def test_un_refus_en_lot_exige_un_motif(
    verificateur_clubs: TestClient,
    club: Any,
    creer_eleve: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    kofi = confirmee(en_base, creer_eleve("kofi", "Kofi", etablissement_id=club.etablissement_id), club)
    url = "/api/admin/clubs/affiliations/refuser"

    assert verificateur_clubs.post(url, json=lot(kofi)).status_code == 422
    reponse = verificateur_clubs.post(url, json={**lot(kofi), "motif": "Élève inconnu de l'établissement."})

    assert reponse.json()["reussies"] == [str(kofi.id)]
    refusee = en_base(lambda db: db.get(Adhesion, kofi.id))
    assert refusee.etat is EtatAdhesion.refusee
    assert refusee.motif_refus == "Élève inconnu de l'établissement."


def test_un_eleve_qui_a_change_detablissement_nest_pas_valide(
    verificateur_clubs: TestClient,
    club: Any,
    creer_eleve: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    eleve = creer_eleve("kofi", "Kofi", etablissement_id=club.etablissement_id)
    kofi = confirmee(en_base, eleve, club)
    ailleurs = etablissement_de(en_base, "savanes")

    async def demenager(db: AsyncSession) -> None:
        (await db.get(Eleve, eleve.id)).etablissement_id = ailleurs

    en_base(demenager)

    reponse = verificateur_clubs.post("/api/admin/clubs/affiliations/valider", json=lot(kofi))

    assert reponse.json()["echecs"][0]["message"] == "Cet élève a changé d'établissement depuis sa demande."


def test_il_faut_le_droit_dapprouver_les_clubs(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    club: Any,
    creer_eleve: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    kofi = confirmee(en_base, creer_eleve("kofi", "Kofi", etablissement_id=club.etablissement_id), club)
    creer_collaborateur("lecteur", droits={("tableau_de_bord", "consulter"), ("clubs", "consulter")})
    connecter_admin(client, "lecteur")

    assert client.post("/api/admin/clubs/affiliations/valider", json=lot(kofi)).status_code == 403


# Secours : seulement sans encadreur actif (spec 053) -----------------------------------------------------------


def test_lequipe_ne_decide_pas_dans_un_club_qui_a_un_encadreur(
    verificateur_clubs: TestClient,
    club: Any,
    creer_eleve: Callable[..., Utilisateur],
    creer_encadreur: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    kofi = confirmee(en_base, creer_eleve("kofi", "Kofi", etablissement_id=club.etablissement_id), club)
    prof = creer_encadreur("prof", etablissement_id=club.etablissement_id)
    rattacher(en_base, prof, club)

    assert verificateur_clubs.get("/api/admin/clubs/affiliations").json()["total"] == 0
    assert verificateur_clubs.get("/api/admin/moi").json()["clubs_a_valider"] == 0
    for decision, corps in (("valider", lot(kofi)), ("refuser", {**lot(kofi), "motif": "Élève inconnu."})):
        reponse = verificateur_clubs.post(f"/api/admin/clubs/affiliations/{decision}", json=corps)
        assert [e["message"] for e in reponse.json()["echecs"]] == [A_UN_ENCADREUR]

    # Suspendu, l'encadreur ne compte plus : l'équipe reprend la main.
    en_base(lambda db: db.execute(update(Utilisateur).where(Utilisateur.id == prof.id).values(statut="suspendu")))
    assert verificateur_clubs.get("/api/admin/clubs/affiliations").json()["total"] == 1
    reponse = verificateur_clubs.post("/api/admin/clubs/affiliations/valider", json=lot(kofi))
    assert reponse.json()["reussies"] == [str(kofi.id)]


# Compteur ---------------------------------------------------------------------------------------------------


def test_le_compteur_additionne_affiliations_et_desistements(
    collaborateur_dre: Callable[[str], TestClient],
    club: Any,
    autre_club: Any,
    creer_eleve: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    confirmee(en_base, creer_eleve("kofi", "Kofi", etablissement_id=club.etablissement_id), club)
    # Celle d'une autre DRE ne compte pas.
    confirmee(en_base, creer_eleve("ama.kara", "Ama de Kara", etablissement_id=autre_club.etablissement_id), autre_club)
    client = collaborateur_dre("grand-lome")

    assert client.get("/api/admin/moi").json()["clubs_a_valider"] == 1
