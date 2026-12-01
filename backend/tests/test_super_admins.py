"""Nommer et retirer un super-administrateur (spec 059). Partie critique : il en reste toujours un."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin import super_admins
from app.admin.dependances import Acces
from app.admin.models import Collaborateur, DoubleAuth, JournalAudit
from app.admin.schemas import RetraitSuperAdminEntree
from app.comptes.models import StatutCompte, Utilisateur
from app.courriel import envoi as courriel
from tests.conftest import Navigateur, code_totp, connecter_admin, moteur_test

COLLABORATEURS = "/api/admin/collaborateurs"
MOTIF = "Relève de l'équipe"
TABLEAU = [{"module": "tableau_de_bord", "action": "consulter"}]


@pytest.fixture
def courriels(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    boite: list[tuple[str, str]] = []

    async def envoyer(destinataire: str, sujet: str, texte: str, html: str | None = None) -> None:
        boite.append((destinataire, sujet))

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    return boite


@pytest.fixture
def chef(client: TestClient, creer_collaborateur: Callable[..., Any], courriels: list[Any]) -> Utilisateur:
    utilisateur = creer_collaborateur("chef", super_admin=True, double_auth=True)
    assert connecter_admin(client).status_code == 200
    return utilisateur


def id_de(en_base: Callable[..., Any], utilisateur: Utilisateur) -> str:
    requete = select(Collaborateur.id).where(Collaborateur.utilisateur_id == utilisateur.id)
    return str(en_base(lambda db: db.scalar(requete)))


def agir(client: TestClient, en_base: Callable[..., Any], identifiant: str, chemin: str, **champs: Any) -> Any:
    en_base(lambda db: db.execute(update(DoubleAuth).values(dernier_pas=None)))
    version = client.get(f"{COLLABORATEURS}/{identifiant}").json()["version"]
    corps = {"version": version, "motif": MOTIF, "code": code_totp()} | champs
    return client.post(f"{COLLABORATEURS}/{identifiant}/{chemin}", json=corps)


def nommer(client: TestClient, en_base: Callable[..., Any], identifiant: str, **champs: Any) -> Any:
    return agir(client, en_base, identifiant, "super-admin", **champs)


def retirer(client: TestClient, en_base: Callable[..., Any], identifiant: str, **champs: Any) -> Any:
    return agir(client, en_base, identifiant, "super-admin/retirer", **({"droits": TABLEAU} | champs))


def test_nommer_puis_retirer(
    client: TestClient,
    chef: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    courriels: list[Any],
    en_base: Callable[..., Any],
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama", droits={("points", "modifier")}, double_auth=True))

    nomme = nommer(client, en_base, ama)
    assert nomme.status_code == 200, nomme.text
    assert nomme.json()["super_admin"] is True and nomme.json()["role_id"] is None
    en_base(lambda db: db.execute(update(DoubleAuth).values(dernier_pas=None)))
    navigateur = Navigateur(client)
    connecter_admin(navigateur, "ama")  # type: ignore[arg-type]
    assert navigateur.get(COLLABORATEURS).status_code == 200

    retire = retirer(client, en_base, ama)
    assert retire.status_code == 200, retire.text
    # Ses anciens droits ne renaissent pas : elle n'a que ceux qu'on lui laisse.
    assert retire.json()["super_admin"] is False and retire.json()["droits"] == TABLEAU
    assert navigateur.get(COLLABORATEURS).status_code == 403
    assert [c[0] for c in courriels] == ["ama@aimes.tg", "ama@aimes.tg"]
    lignes = en_base(lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action.like("super_admin_%")))).all()
    assert [ligne.details["motif"] for ligne in lignes] == [MOTIF, MOTIF]


def test_retirer_en_laissant_un_role(
    client: TestClient, chef: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama", super_admin=True, double_auth=True))
    analyste = next(r for r in client.get("/api/admin/catalogue").json()["roles"] if r["libelle"] == "Analyste")

    reponse = retirer(
        client, en_base, ama, role_id=analyste["id"], role_version=analyste["version"], droits=analyste["droits"]
    )

    assert reponse.json()["role_id"] == analyste["id"] and reponse.json()["sur_mesure"] is False


@pytest.mark.parametrize(
    ("options", "statut"),
    [
        ({"double_auth": False}, 409),
        ({"double_auth": True, "perimetre_dre": "kara"}, 422),
        ({"double_auth": True, "fin_acces": datetime.now(UTC) + timedelta(days=2)}, 422),
        ({"double_auth": True, "super_admin": True}, 409),
    ],
)
def test_une_personne_ineligible_nest_pas_nommee(
    client: TestClient,
    chef: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    options: dict[str, Any],
    statut: int,
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama", **options))
    assert nommer(client, en_base, ama).status_code == statut


@pytest.mark.parametrize("statut", [StatutCompte.suspendu, StatutCompte.revoque])
def test_un_compte_inactif_nest_pas_nomme(
    client: TestClient,
    chef: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    statut: StatutCompte,
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama", double_auth=True))
    en_base(lambda db: db.execute(update(Utilisateur).where(Utilisateur.identifiant == "ama").values(statut=statut)))
    assert nommer(client, en_base, ama).status_code == 409


def test_une_adresse_toute_neuve_nest_pas_nommee(
    client: TestClient, chef: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama", double_auth=True))
    recent = datetime.now(UTC) - timedelta(hours=1)
    en_base(lambda db: db.execute(update(Collaborateur).where(Collaborateur.id == ama).values(email_change_le=recent)))
    assert nommer(client, en_base, ama).status_code == 409


def test_un_invite_nest_pas_nomme(client: TestClient, chef: Utilisateur, en_base: Callable[..., Any]) -> None:
    corps = {"email": "ama@aimes.tg", "prenom": "A", "nom": "K"}
    ama = client.post(COLLABORATEURS, json=corps).json()["collaborateur"]["id"]
    assert nommer(client, en_base, ama).status_code == 409


def test_un_code_faux_ou_une_fiche_perimee_est_refuse(
    client: TestClient, chef: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama", super_admin=True, double_auth=True))
    assert retirer(client, en_base, ama, code="000000").status_code == 422
    assert retirer(client, en_base, ama, version=99).status_code == 409
    assert client.get(f"{COLLABORATEURS}/{ama}").json()["super_admin"] is True


def test_on_ne_se_nomme_ni_ne_se_retire_soi_meme(
    client: TestClient, chef: Utilisateur, en_base: Callable[..., Any]
) -> None:
    moi = id_de(en_base, chef)
    assert nommer(client, en_base, moi).status_code == 403
    assert retirer(client, en_base, moi).status_code == 403


@pytest.mark.parametrize("autres", [0, 1])
def test_deux_retraits_simultanes_laissent_un_super_administrateur(
    chef: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any], autres: int
) -> None:
    second = creer_collaborateur("second", super_admin=True, double_auth=True)
    for i in range(autres):
        creer_collaborateur(f"autre{i}", super_admin=True, double_auth=True)

    async def course() -> list[Any]:
        async def retrait(auteur: Utilisateur, cible: Utilisateur) -> None:
            async with AsyncSession(moteur_test, expire_on_commit=False) as db:
                profil = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == auteur.id))
                vise = await db.scalar(select(Collaborateur.id).where(Collaborateur.utilisateur_id == cible.id))
                compte = await db.get(Utilisateur, auteur.id)
                assert profil and compte and vise
                entree = RetraitSuperAdminEntree(version=1, motif=MOTIF, code="000000", droits=[])
                await super_admins.retirer(db, Acces(compte, profil), vise, entree, "ip")

        return await asyncio.gather(retrait(chef, second), retrait(second, chef), return_exceptions=True)

    issues = asyncio.run(course())

    # Même avec un troisième : celui qui vient d'être retiré ne retire plus personne.
    assert sorted(type(i).__name__ for i in issues) == ["NoneType", "Refus"], issues
    requete = select(func.count()).select_from(Collaborateur).where(Collaborateur.super_admin)
    assert en_base(lambda db: db.scalar(requete)) == 1 + autres
