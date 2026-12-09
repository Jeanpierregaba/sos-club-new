"""La fiche d'un club (spec 070) : sa vie en public, sans aucune donnée d'élève ; ses membres, sous leur nom et leur
classe, pour son seul cercle (ADR-0022)."""

from collections.abc import Callable
from typing import Any
from uuid import uuid7

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.clubs.models import Adhesion, Club, EtatAdhesion, EtatClub, Poste, PosteBureau
from app.comptes.models import Sexe, Utilisateur
from app.eleves.models import Classe, Eleve, FicheEleve
from app.points.models import MouvementPoints
from tests.agenda import publie
from tests.conftest import Navigateur, connecter_admin
from tests.espace_club import connecter, rattacher, scene
from tests.forums import CLUB, MES, ouvrir, publier

pytestmark = pytest.mark.usefixtures("annuaire")

LECTURE_CLUBS = {("tableau_de_bord", "consulter"), ("clubs", "consulter")}


def nommer(
    en_base: Callable[..., Any], compte: Utilisateur, prenom: str, nom: str, classe: Classe | None = None
) -> None:
    async def ecrire(db: AsyncSession) -> None:
        await db.execute(update(Utilisateur).where(Utilisateur.id == compte.id).values(prenom=prenom, nom=nom))
        if classe is not None:
            await db.execute(update(Eleve).where(Eleve.utilisateur_id == compte.id).values(classe=classe))

    en_base(ecrire)


@pytest.fixture
def s(
    client: TestClient,
    creer_eleve: Any,
    creer_club: Any,
    creer_encadreur: Any,
    creer_collaborateur: Any,
    en_base: Any,
) -> dict[str, Any]:
    """Le club de la scène : présidente Zoé Lawson (Tle), membre Yawa Mensah (1re, secrétaire), encadrant Kossi
    Agbeko ; un élève extérieur ; Kofi Amouzou, dont l'affiliation attend."""
    s = scene(client, creer_eleve, creer_club, creer_encadreur, creer_collaborateur, en_base)
    nommer(en_base, s["president"], "Zoé", "Lawson", Classe.terminale)
    nommer(en_base, s["membre"], "Yawa", "Mensah", Classe.premiere)
    nommer(en_base, s["encadreur"], "Kossi", "Agbeko")

    async def preparer(db: AsyncSession) -> None:
        adhesion = await db.scalar(select(Adhesion).where(Adhesion.eleve_id == s["membre"].id))
        assert adhesion is not None
        db.add(PosteBureau(club_id=s["club"].id, adhesion_id=adhesion.id, poste=Poste.secretaire_general))
        # 40 points gagnés par la membre : 20 pour le club.
        db.add(
            MouvementPoints(
                utilisateur_id=s["membre"].id, action="eleve.republication", montant=40, cle=f"test:{uuid7()}",
                club_id=s["club"].id, demi_points_club=40,
            )
        )  # fmt: skip

    en_base(preparer)
    attente = creer_eleve("attente", "Kofi Pseudo", etablissement_id=s["club"].etablissement_id)
    nommer(en_base, attente, "Kofi", "Amouzou")
    # Sans la marque `eleves_membres`, l'élève n'a pas d'affiliation : on écrit celle qui attend.
    en_base(lambda db: _ajouter(db, attente.id, s["club"].id))
    s["nav_attente"] = connecter(client, "attente")
    return s


async def _ajouter(db: AsyncSession, eleve_id: Any, club_id: Any) -> None:
    db.add(Adhesion(eleve_id=eleve_id, club_id=club_id, etat=EtatAdhesion.en_attente_validation))


def fiche(client: TestClient, club_id: Any) -> Any:
    reponse = Navigateur(client).get(f"/api/clubs/{club_id}")
    assert reponse.status_code == 200, reponse.text
    return reponse


def vie(navigateur: Any, club_id: Any) -> Any:
    return navigateur.get(f"/api/clubs/{club_id}/vie")


# Fiche publique ------------------------------------------------------------------------------------------------------


def test_la_fiche_publique_montre_la_vie_du_club(client: TestClient, s: dict[str, Any]) -> None:
    corps = fiche(client, s["club"].id).json()

    assert corps["points"] == 20
    # La présidente et la membre ; l'affiliation en attente ne compte pas.
    assert corps["nombre_membres"] == 2
    assert corps["nombre_encadreurs"] == 1
    assert corps["encadreurs"] == [{"prenom": "Kossi", "nom": "Agbeko", "fonction": "enseignant"}]
    assert corps["evenements_a_venir"] == []
    assert corps["forums"] == []


def test_la_fiche_publique_ne_montre_aucune_donnee_d_eleve(
    client: TestClient, s: dict[str, Any], en_base: Callable[..., Any], creer_collaborateur: Any
) -> None:
    publier(s, en_base)
    ouvrir(s["nav_encadreur"], "prive", titre="Entre nous, le club")

    texte = fiche(client, s["club"].id).text

    for secret in ("Yawa", "Mensah", "Lawson", "Amouzou", "Zoé la Présidente", "Ama du Golfe", "Kofi Pseudo"):
        assert secret not in texte
    for classe in ('"1re"', '"tle"'):
        assert classe not in texte
    # Ni les forums privés.
    assert "Entre nous" not in texte


def test_la_fiche_montre_les_evenements_et_les_forums_publics(
    client: TestClient, s: dict[str, Any], en_base: Callable[..., Any], creer_collaborateur: Any
) -> None:
    evenement = publie(client, creer_collaborateur, auteur="encadreur1")
    forum_id = publier(s, en_base)
    ouvrir(s["nav_encadreur"], "prive", titre="Entre nous, le club")

    corps = fiche(client, s["club"].id).json()

    assert [e["id"] for e in corps["evenements_a_venir"]] == [evenement["id"]]
    assert corps["evenements_passes"] == []
    assert [f["id"] for f in corps["forums"]] == [forum_id]
    assert corps["forums"][0]["visibilite"] == "public"


def test_un_club_en_constitution_a_sa_fiche(client: TestClient, s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    en_base(
        lambda db: db.execute(
            update(Club).where(Club.id == s["club"].id).values(etat=EtatClub.en_constitution, actif_le=None)
        )
    )

    corps = fiche(client, s["club"].id).json()

    assert corps["statut"] == "en_constitution"
    assert corps["nombre_membres"] == 2


@pytest.mark.parametrize("etat", [EtatClub.refuse, EtatClub.en_attente])
def test_un_club_ancien_regime_est_introuvable(
    client: TestClient, s: dict[str, Any], en_base: Callable[..., Any], etat: EtatClub
) -> None:
    en_base(
        lambda db: db.execute(
            update(Club)
            .where(Club.id == s["club"].id)
            .values(etat=etat, motif_refus="Motif" if etat is EtatClub.refuse else None)
        )
    )

    assert Navigateur(client).get(f"/api/clubs/{s['club'].id}").status_code == 404
    assert vie(s["nav_membre"], s["club"].id).status_code == 404


# Membres et bureau ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("qui", ["nav_president", "nav_membre", "nav_encadreur"])
def test_le_cercle_du_club_voit_les_membres(s: dict[str, Any], qui: str) -> None:
    reponse = vie(s[qui], s["club"].id)

    assert reponse.status_code == 200, reponse.text
    membres = reponse.json()["membres"]
    # Par nom, avec prénom, classe et poste ; ni identifiant, ni coordonnées, ni pseudonyme.
    assert membres == [
        {
            "prenom": "Zoé", "nom": "Lawson", "classe": "tle", "president": True, "poste": None,
            "intitule": "Président/e", "rang": 0,
        },
        {
            "prenom": "Yawa", "nom": "Mensah", "classe": "1re", "president": False, "poste": "secretaire_general",
            "intitule": "Secrétaire général/e", "rang": 2,
        },
    ]  # fmt: skip


def test_les_intitules_du_bureau_saccordent_au_sexe(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    async def renseigner(db: AsyncSession) -> None:
        db.add(FicheEleve(utilisateur_id=s["president"].id, annee_scolaire="2026-2027", sexe=Sexe.feminin))
        db.add(FicheEleve(utilisateur_id=s["membre"].id, annee_scolaire="2026-2027", sexe=Sexe.feminin))

    en_base(renseigner)
    reponse = vie(s["nav_encadreur"], s["club"].id)

    assert reponse.status_code == 200, reponse.text
    membres = reponse.json()["membres"]
    assert [(m["intitule"], m["rang"]) for m in membres] == [("Présidente", 0), ("Secrétaire générale", 2)]
    # Le sexe accorde l'intitulé sans être transmis.
    assert "sexe" not in reponse.text and "feminin" not in reponse.text


def test_les_membres_et_encadrants_voient_les_forums_prives(s: dict[str, Any]) -> None:
    prive = ouvrir(s["nav_encadreur"], "prive", titre="Entre nous, le club")

    for qui in ("nav_membre", "nav_encadreur"):
        forums = vie(s[qui], s["club"].id).json()["forums_prives"]
        assert [f["id"] for f in forums] == [prive["id"]]
    # Le lien du site ouvre bien ce forum pour un membre.
    assert s["nav_membre"].get(f"{CLUB}/{prive['id']}").status_code == 200


@pytest.mark.parametrize("qui", ["nav_exterieur", "nav_attente"])
def test_hors_du_cercle_le_club_est_introuvable(s: dict[str, Any], qui: str) -> None:
    reponse = vie(s[qui], s["club"].id)

    assert reponse.status_code == 404
    assert "Mensah" not in reponse.text


def test_un_encadrant_d_un_autre_club_est_refuse(
    client: TestClient, s: dict[str, Any], creer_eleve: Any, creer_club: Any, creer_encadreur: Any, en_base: Any
) -> None:
    autre = creer_club(creer_eleve("president2", "Yao des Savanes", dre="kara"), nom="Club voisin")
    rattacher(en_base, creer_encadreur("encadreur2", dre="kara", etablissement_id=autre.etablissement_id), autre)

    assert vie(connecter(client, "encadreur2"), s["club"].id).status_code == 404
    assert vie(connecter(client, "president2"), s["club"].id).status_code == 404


def test_un_visiteur_doit_se_connecter(client: TestClient, s: dict[str, Any]) -> None:
    assert vie(Navigateur(client), s["club"].id).status_code == 401


@pytest.mark.parametrize(
    ("droits", "perimetre", "voit"),
    [
        (LECTURE_CLUBS, None, True),
        (LECTURE_CLUBS, "grand-lome", True),
        (LECTURE_CLUBS, "kara", False),
        ({("tableau_de_bord", "consulter")}, None, False),
    ],
)
def test_l_equipe_habilitee_voit_les_membres_sans_les_forums_prives(
    client: TestClient,
    s: dict[str, Any],
    creer_collaborateur: Any,
    droits: set[tuple[str, str]],
    perimetre: str | None,
    voit: bool,
) -> None:
    ouvrir(s["nav_encadreur"], "prive", titre="Entre nous, le club")
    creer_collaborateur("lecteur", droits=droits, perimetre_dre=perimetre, double_auth=True)
    equipe = Navigateur(client)
    assert connecter_admin(equipe, "lecteur").status_code == 200

    reponse = vie(equipe, s["club"].id)

    if not voit:
        assert reponse.status_code == 404
        return
    assert reponse.status_code == 200, reponse.text
    assert [m["nom"] for m in reponse.json()["membres"]] == ["Lawson", "Mensah"]
    # L'équipe lit les forums privés depuis l'admin, pas depuis la fiche.
    assert reponse.json()["forums_prives"] == []


def test_un_membre_parti_n_apparait_plus(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    en_base(
        lambda db: db.execute(
            update(Adhesion).where(Adhesion.eleve_id == s["membre"].id).values(etat=EtatAdhesion.retiree)
        )
    )

    membres = vie(s["nav_president"], s["club"].id).json()["membres"]

    assert [m["nom"] for m in membres] == ["Lawson"]


def test_un_membre_parti_ou_ancien_eleve_perd_l_acces(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    from datetime import UTC, datetime

    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.id == s["membre"].id).values(ancien_eleve_le=datetime.now(UTC))
        )
    )
    assert vie(s["nav_membre"], s["club"].id).status_code == 404
    # L'ancien élève ne figure plus parmi les membres, ni au compteur public.
    assert [m["nom"] for m in vie(s["nav_president"], s["club"].id).json()["membres"]] == ["Lawson"]

    en_base(
        lambda db: db.execute(update(Utilisateur).where(Utilisateur.id == s["membre"].id).values(ancien_eleve_le=None))
    )
    en_base(
        lambda db: db.execute(
            update(Adhesion).where(Adhesion.eleve_id == s["membre"].id).values(etat=EtatAdhesion.retiree)
        )
    )
    assert vie(s["nav_membre"], s["club"].id).status_code == 404


def test_le_compteur_public_compte_la_liste(client: TestClient, s: dict[str, Any]) -> None:
    membres = vie(s["nav_president"], s["club"].id).json()["membres"]

    assert fiche(client, s["club"].id).json()["nombre_membres"] == len(membres)


def test_un_encadrant_rattache_mais_non_verifie_est_refuse(
    client: TestClient, s: dict[str, Any], creer_encadreur: Any, en_base: Any
) -> None:
    from app.encadreurs.models import EtatVerification

    attente = creer_encadreur(
        "encadreur_attente", etablissement_id=s["club"].etablissement_id, etat=EtatVerification.en_attente
    )
    rattacher(en_base, attente, s["club"])

    assert vie(connecter(client, "encadreur_attente"), s["club"].id).status_code == 404


def test_un_collaborateur_sans_double_auth_ou_hors_delai_est_refuse(
    client: TestClient, s: dict[str, Any], creer_collaborateur: Any, en_base: Any
) -> None:
    from datetime import UTC, datetime, timedelta

    from app.admin.models import Collaborateur

    creer_collaborateur("sans2fa", droits=LECTURE_CLUBS)
    sans = Navigateur(client)
    # Connecté, mais sa double authentification n'est pas activée : ses droits sensibles attendent.
    assert connecter_admin(sans, "sans2fa").status_code == 200
    assert vie(sans, s["club"].id).status_code == 404

    lecteur = creer_collaborateur("expire", droits=LECTURE_CLUBS, double_auth=True)
    equipe = Navigateur(client)
    assert connecter_admin(equipe, "expire").status_code == 200
    assert vie(equipe, s["club"].id).status_code == 200
    en_base(
        lambda db: db.execute(
            update(Collaborateur)
            .where(Collaborateur.utilisateur_id == lecteur.id)
            .values(fin_acces=datetime.now(UTC) - timedelta(minutes=1))
        )
    )
    assert vie(equipe, s["club"].id).status_code in (401, 404)


def test_mes_forums_reste_inchange(s: dict[str, Any]) -> None:
    """La nouvelle route ne touche pas l'espace de l'encadrant."""
    assert s["nav_encadreur"].get(MES).status_code == 200
