"""Championnat Génie Imhotep : ce que voit le public (spec 068, ADR-0020).

Aucune réponse publique ne porte de nom, de prénom, de contact ni d'identifiant de compte ; un joueur primé paraît par
son pseudonyme, ou sans nom ni club (le site écrit « Un élève de <établissement> ») s'il s'est opposé aux classements
ou si son compte est effacé."""

import re
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.comptes.models import StatutCompte, Utilisateur
from app.genie_imhotep.models import EtatInscriptionGenie
from tests.conftest import Navigateur
from tests.genie import (
    ADMIN,
    PUBLIC,
    TOUT,
    ClubTest,
    collaborateur,
    edition_en_jeu,
    etablissements,
    monter_club,
    reussi,
    valider_en_base,
)

pytestmark = pytest.mark.usefixtures("annuaire")

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
ETAPES_JUSQUA_FINALE = ("communale", "inspectorale", "regionale", "quart", "demi", "finale")


@pytest.fixture
def chef(client: TestClient, creer_collaborateur: Callable[..., Any]) -> Navigateur:
    return collaborateur(client, creer_collaborateur, "chef.genie", droits=TOUT)


@pytest.fixture
def edition(chef: Navigateur) -> dict[str, Any]:
    return edition_en_jeu(chef)


@pytest.fixture
def fabrique(
    client: TestClient,
    en_base: Callable[..., Any],
    creer_eleve: Callable[..., Any],
    creer_encadreur: Callable[..., Any],
    creer_club: Callable[..., Any],
    edition: dict[str, Any],
) -> Callable[..., ClubTest]:
    compte = {"n": 0}

    def fabriquer(prefixe: str, etat: EtatInscriptionGenie | None = EtatInscriptionGenie.validee) -> ClubTest:
        rang = compte["n"]
        compte["n"] += 1
        lieu = etablissements(en_base, "grand-lome", rang + 1)[rang]
        club = monter_club(
            client, en_base, creer_eleve, creer_encadreur, creer_club,
            prefixe=prefixe, nombre_eleves=6, etablissement_id=lieu,
        )  # fmt: skip
        if etat is not None:
            valider_en_base(en_base, club, edition["id"], etat)
        return club

    return fabriquer


def championnat(chef: Navigateur, edition: dict[str, Any], a: ClubTest, b: ClubTest) -> None:
    """Une préfectorale entre a et b, puis a et b qualifiés sans rencontre jusqu'à la finale, que a gagne."""
    base = f"{ADMIN}/editions/{edition['id']}"
    for etape in ETAPES_JUSQUA_FINALE:
        for club in (a, b):
            reussi(
                chef.post(
                    f"{base}/qualifications",
                    json={"etape": etape, "club_id": str(club.club.id), "motif": "Seul club de son groupe."},
                )
            )
    reussi(
        chef.post(
            f"{base}/rencontres",
            json={
                "etape": "finale",
                "groupe": "Finale",
                "club_a_id": str(a.club.id),
                "club_b_id": str(b.club.id),
                "points_a": 150,
                "points_b": 140,
                "joue_le": "2027-05-20",
            },
        )
    )


def primer(chef: Navigateur, edition: dict[str, Any], eleve: Utilisateur, distinction: str, rang: int = 1) -> None:
    reponse = chef.post(
        f"{ADMIN}/editions/{edition['id']}/primes",
        json={"eleve_id": str(eleve.id), "distinction": distinction, "rang": rang},
    )
    assert reponse.status_code == 204, reponse.text


def test_la_liste_des_editions(client: TestClient, chef: Navigateur, edition: dict[str, Any]) -> None:
    reponse = client.get(f"{PUBLIC}/editions")
    assert reponse.status_code == 200
    editions = reponse.json()["editions"]
    assert [(e["numero"], e["annee_scolaire"], e["champion"]) for e in editions] == [(2, "2026-2027", None)]
    assert not UUID_RE.search(reponse.text)


def test_une_edition_sans_resultat(
    client: TestClient, edition: dict[str, Any], fabrique: Callable[..., ClubTest]
) -> None:
    fabrique("alpha")
    fabrique("beta", etat=EtatInscriptionGenie.envoyee)
    fabrique("gamma", etat=None)

    page = reussi(client.get(f"{PUBLIC}/editions/2026-2027"))

    assert page["numero"] == 2
    assert page["coup_envoi"] is not None
    # Seuls les clubs validés sont publics.
    assert [c["nom"] for c in page["clubs"]] == ["Club Santé alpha"]
    assert page["clubs"][0]["dre"] == "Grand Lomé"
    assert (page["rencontres"], page["champion"], page["primes"]) == ([], None, [])


def test_une_annee_inconnue(client: TestClient, edition: dict[str, Any]) -> None:
    assert client.get(f"{PUBLIC}/editions/2040-2041").status_code == 404
    assert client.get(f"{PUBLIC}/editions/n-importe-quoi").status_code == 404


def test_le_palmares_sans_aucune_donnee_personnelle(
    client: TestClient, chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest]
) -> None:
    a, b = fabrique("alpha"), fabrique("beta")
    championnat(chef, edition, a, b)
    primer(chef, edition, a.eleves[0], "Meilleur joueur de la finale")

    reponse = client.get(f"{PUBLIC}/editions/2026-2027")
    assert reponse.status_code == 200
    page = reponse.json()

    assert page["champion"]["nom"] == "Club Santé alpha"
    finale = page["rencontres"][-1]
    assert (finale["etape"], finale["club_a"]["nom"], finale["points_a"], finale["gagnant"]) == (
        "finale",
        "Club Santé alpha",
        150,
        "a",
    )
    assert [q["etape"] for q in page["qualifications"]].count("finale") == 2
    assert [(p["joueur"], p["club"], p["distinction"]) for p in page["primes"]] == [
        ("alphaJoueur 1", "Club Santé alpha", "Meilleur joueur de la finale")
    ]
    # Ni identifiant, ni nom de famille, ni contact, ni coordonnées du chef d'établissement.
    assert not UUID_RE.search(reponse.text)
    for interdit in ("+228", "Amegee", "Komi", "@", "nom_famille", "eleve_id"):
        assert interdit not in reponse.text
    nom_de_famille = a.eleves[0].nom
    assert nom_de_famille not in reponse.text
    liste = client.get(f"{PUBLIC}/editions").json()["editions"]
    assert liste[0]["champion"]["nom"] == "Club Santé alpha"


def test_un_prime_qui_sest_oppose_ou_qui_est_efface(
    client: TestClient,
    chef: Navigateur,
    edition: dict[str, Any],
    fabrique: Callable[..., ClubTest],
    en_base: Callable[..., Any],
) -> None:
    a = fabrique("alpha")
    primer(chef, edition, a.eleves[0], "Meilleur joueur", 1)
    primer(chef, edition, a.eleves[1], "Fair-play", 2)
    primer(chef, edition, a.eleves[2], "Révélation", 3)

    async def masquer(db: Any) -> None:
        await db.execute(
            update(Utilisateur).where(Utilisateur.id == a.eleves[0].id).values(masquer_des_classements=True)
        )
        await db.execute(
            update(Utilisateur).where(Utilisateur.id == a.eleves[1].id).values(statut=StatutCompte.effacement)
        )

    en_base(masquer)

    page = reussi(client.get(f"{PUBLIC}/editions/2026-2027"))
    etablissement = page["clubs"][0]["etablissement"]
    assert [(p["joueur"], p["etablissement"]) for p in page["primes"]] == [
        (None, etablissement),
        (None, etablissement),
        ("alphaJoueur 3", etablissement),
    ]
    # Anonyme, il ne garde pas non plus son club.
    assert [p["club"] for p in page["primes"]] == [None, None, "Club Santé alpha"]
