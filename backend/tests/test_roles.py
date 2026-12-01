"""Rôles des collaborateurs (spec 059) : création, propagation aux personnes qui les suivent, droits d'accès."""

import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin import collaborateurs as service
from app.admin import roles as service_roles
from app.admin.catalogue import DROITS_DES_ROLES, MODULES, RoleDepart
from app.admin.dependances import Acces
from app.admin.erreurs import Refus
from app.admin.models import Collaborateur, JournalAudit, Permission, RoleCollaborateur
from app.admin.schemas import DroitsEntree, RoleModifEntree
from app.comptes.models import StatutCompte, Utilisateur
from app.referentiel.normalisation import normaliser
from tests.conftest import Navigateur, connecter_admin, moteur_test

ROLES = "/api/admin/roles"
COLLABORATEURS = "/api/admin/collaborateurs"
MOTIF = "Nouvelle organisation"


def grille(*cles: str) -> list[dict[str, str]]:
    return [dict(zip(("module", "action"), c.split(":"), strict=True)) for c in cles]


TABLEAU = "tableau_de_bord:consulter"
STATS = "statistiques:consulter"
JOURNAL = "journal:consulter"


@pytest.fixture
def chef(client: TestClient, creer_collaborateur: Callable[..., Any]) -> Utilisateur:
    utilisateur = creer_collaborateur("chef", super_admin=True, double_auth=True)
    assert connecter_admin(client).status_code == 200
    return utilisateur


@pytest.fixture
def role(client: TestClient, chef: Utilisateur) -> dict[str, Any]:
    return creer(client).json()


def creer(client: TestClient, nom: str = "Veille", *cles: str) -> Any:
    corps = {"nom": nom, "droits": grille(*(cles or (TABLEAU, STATS))), "motif": MOTIF}
    return client.post(ROLES, json=corps)


def id_de(en_base: Callable[..., Any], utilisateur: Utilisateur) -> str:
    requete = select(Collaborateur.id).where(Collaborateur.utilisateur_id == utilisateur.id)
    return str(en_base(lambda db: db.scalar(requete)))


def fiche(client: TestClient, identifiant: str) -> dict[str, Any]:
    return client.get(f"{COLLABORATEURS}/{identifiant}").json()


def donner(client: TestClient, identifiant: str, role_id: str | None, *cles: str, **autres: Any) -> Any:
    corps = {
        "version": fiche(client, identifiant)["version"],
        "role_id": role_id,
        "role_version": version_du_role(client, role_id),
        "droits": grille(*cles),
        "motif": MOTIF,
    }
    return client.put(f"{COLLABORATEURS}/{identifiant}/permissions", json=corps | autres)


def version_du_role(client: TestClient, role_id: str | None) -> int | None:
    roles = client.get("/api/admin/catalogue").json()["roles"]
    return next((r["version"] for r in roles if r["id"] == role_id), None)


def enregistrer(client: TestClient, role: dict[str, Any], *cles: str, **autres: Any) -> Any:
    droits = grille(*cles)
    vu = client.post(f"{ROLES}/{role['id']}/apercu", json={"droits": droits}).json()
    corps = {
        "nom": role["nom"],
        "droits": droits,
        "motif": MOTIF,
        "version": vu["version"],
        "suiveurs": [p["id"] for p in vu["touches"]],
    }
    return client.put(f"{ROLES}/{role['id']}", json=corps | autres)


def journal(en_base: Callable[..., Any], action: str) -> list[JournalAudit]:
    return en_base(lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action == action))).all()


def test_les_roles_dorigine_sont_repris(client: TestClient, chef: Utilisateur) -> None:
    roles = {r["nom"]: r for r in client.get(ROLES).json()}

    assert len(roles) == len(RoleDepart)
    assert roles["Analyste"]["nb_droits"] == len(DROITS_DES_ROLES[RoleDepart.analyste])
    assert roles["Analyste"]["actif"] is True


def test_un_role_se_cree_et_entre_au_catalogue(
    client: TestClient, chef: Utilisateur, en_base: Callable[..., Any]
) -> None:
    reponse = creer(client)

    assert reponse.status_code == 201
    assert "Veille" in [r["libelle"] for r in client.get("/api/admin/catalogue").json()["roles"]]
    (ligne,) = journal(en_base, "role_cree")
    assert ligne.auteur_id == chef.id and ligne.details["motif"] == MOTIF


@pytest.mark.parametrize("nom", ["MODERATEUR  editorial", "veille", "VÉILLE"])
def test_deux_roles_nont_pas_le_meme_nom(client: TestClient, role: dict[str, Any], nom: str) -> None:
    assert creer(client, nom).status_code == 409
    analyste = next(r for r in client.get(ROLES).json() if r["nom"] == "Analyste")
    assert enregistrer(client, analyste, TABLEAU, nom=nom).status_code == 409


@pytest.mark.parametrize(
    "corps",
    [
        {"droits": []},
        {"droits": grille("collaborateurs:consulter")},
        {"nom": "  "},
        {"nom": "Super-administrateur"},
        {"nom": "Sur mesure"},
        {"nom": "a\x00b"},
        {"description": "a\x00b"},
        {"nom": "x" * 101},
        {"motif": "a"},
    ],
)
def test_un_role_invalide_est_refuse(client: TestClient, chef: Utilisateur, corps: dict[str, Any]) -> None:
    complet = {"nom": "Veille", "droits": grille(TABLEAU), "motif": MOTIF} | corps
    assert client.post(ROLES, json=complet).status_code == 422


def test_les_droits_dun_role_se_propagent_a_ceux_qui_le_suivent(
    client: TestClient,
    role: dict[str, Any],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    gens = {n: id_de(en_base, creer_collaborateur(n)) for n in ("ama", "kofi", "yao")}
    for nom in ("ama", "kofi"):
        assert donner(client, gens[nom], role["id"], TABLEAU, STATS).json()["sur_mesure"] is False
    assert donner(client, gens["yao"], role["id"], TABLEAU).json()["sur_mesure"] is True
    ama, yao = Navigateur(client), Navigateur(client)
    connecter_admin(ama, "ama")  # type: ignore[arg-type]
    connecter_admin(yao, "yao")  # type: ignore[arg-type]
    assert ama.get("/api/admin/journal").status_code == 403

    reponse = enregistrer(client, role, TABLEAU, JOURNAL)

    assert reponse.status_code == 200, reponse.text
    assert (reponse.json()["nb_suivent"], reponse.json()["nb_sur_mesure"]) == (2, 1)
    assert ama.get("/api/admin/journal").status_code == 200
    assert yao.get("/api/admin/journal").status_code == 403
    for nom in ("ama", "kofi"):
        droits = fiche(client, gens[nom])["droits"]
        assert {f"{d['module']}:{d['action']}" for d in droits} == {TABLEAU, JOURNAL}
    assert [d["module"] for d in fiche(client, gens["yao"])["droits"]] == ["tableau_de_bord"]
    (ligne,) = journal(en_base, "role_modifie")
    assert ligne.details["ajoutes"] == [JOURNAL] and ligne.details["retires"] == [STATS]
    assert set(ligne.details["collaborateurs"]) == {gens["ama"], gens["kofi"]}


def test_un_droit_retire_du_role_est_refuse_a_la_requete_suivante(
    client: TestClient, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama_id = id_de(en_base, creer_collaborateur("ama"))
    donner(client, ama_id, role["id"], TABLEAU, STATS)
    ama = Navigateur(client)
    connecter_admin(ama, "ama")  # type: ignore[arg-type]
    assert ama.get("/api/admin/tableau-de-bord").status_code == 200

    assert enregistrer(client, role, STATS).status_code == 200

    assert ama.get("/api/admin/tableau-de-bord").status_code == 403


def test_lapercu_dit_qui_est_touche_et_qui_doit_activer_la_double_auth(
    client: TestClient, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    sans = id_de(en_base, creer_collaborateur("sans"))
    avec = id_de(en_base, creer_collaborateur("avec", double_auth=True))
    for identifiant in (sans, avec):
        donner(client, identifiant, role["id"], TABLEAU, STATS)

    vu = client.post(f"{ROLES}/{role['id']}/apercu", json={"droits": grille(TABLEAU, "moderation:consulter")}).json()

    assert vu["ajoutes"] == grille("moderation:consulter") and vu["retires"] == grille(STATS)
    assert {p["id"]: p["double_auth_a_activer"] for p in vu["touches"]} == {sans: True, avec: False}


def test_un_apercu_perime_est_refuse(
    client: TestClient, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    # Une personne suit le rôle sans avoir été montrée par l'aperçu.
    donner(client, id_de(en_base, creer_collaborateur("ama")), role["id"], TABLEAU, STATS)
    assert enregistrer(client, role, TABLEAU, suiveurs=[]).status_code == 409
    # Le rôle a changé depuis.
    assert enregistrer(client, role, TABLEAU, version=role["version"] - 1).status_code == 409
    assert client.get(f"{ROLES}/{role['id']}").json()["nb_droits"] == 2


def test_renommer_un_role_ne_touche_personne(
    client: TestClient, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama"))
    donner(client, ama, role["id"], TABLEAU, STATS)
    version = fiche(client, ama)["version"]

    assert enregistrer(client, role, TABLEAU, STATS, nom="Veille nationale", suiveurs=[]).status_code == 200

    assert fiche(client, ama)["version"] == version


def test_un_role_desactive_ne_se_donne_plus(
    client: TestClient, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama, kofi = (id_de(en_base, creer_collaborateur(n)) for n in ("ama", "kofi"))
    donner(client, ama, role["id"], TABLEAU, STATS)

    url = f"{ROLES}/{role['id']}/desactiver"
    assert client.post(url, json={"motif": MOTIF}).json()["actif"] is False
    assert client.post(url, json={"motif": MOTIF}).status_code == 409

    assert donner(client, kofi, role["id"], TABLEAU, STATS).status_code == 422
    invitation = {
        "email": "x@aimes.tg",
        "prenom": "X",
        "nom": "Y",
        "role_id": role["id"],
        "droits": grille(TABLEAU),
    } | {"role_version": version_du_role(client, role["id"])}
    assert client.post(COLLABORATEURS, json=invitation).status_code == 422
    # Celle qui l'a le garde, et sa fiche se modifie toujours.
    assert len(fiche(client, ama)["droits"]) == 2
    assert donner(client, ama, role["id"], TABLEAU).status_code == 200
    assert client.post(f"{ROLES}/{role['id']}/reactiver", json={"motif": MOTIF}).json()["actif"] is True
    assert donner(client, kofi, role["id"], TABLEAU, STATS).status_code == 200


def test_sur_mesure_puis_realigne(
    client: TestClient, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama"))

    assert donner(client, ama, role["id"], TABLEAU, JOURNAL).json()["sur_mesure"] is True
    realigne = donner(client, ama, role["id"], TABLEAU, STATS).json()
    assert realigne["sur_mesure"] is False and realigne["role_id"] == role["id"]
    sans = donner(client, ama, None, TABLEAU, STATS).json()
    assert sans["sur_mesure"] is True and sans["role_id"] is None


def test_une_fiche_perimee_est_refusee(
    client: TestClient, chef: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama"))
    version = fiche(client, ama)["version"]
    assert donner(client, ama, None, TABLEAU, version=version).status_code == 200

    assert donner(client, ama, None, STATS, version=version).status_code == 409


def test_un_compte_revoque_ne_se_modifie_plus(
    client: TestClient, chef: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama"))
    client.post(f"{COLLABORATEURS}/{ama}/revoquer", json={"motif": MOTIF})

    assert donner(client, ama, None, TABLEAU).status_code == 409


def test_inviter_avec_un_role(client: TestClient, role: dict[str, Any]) -> None:
    def inviter(email: str, *cles: str) -> dict[str, Any]:
        corps = {"email": email, "prenom": "A", "nom": "B", "role_id": role["id"], "droits": grille(*cles)} | {
            "role_version": role["version"]
        }
        return client.post(COLLABORATEURS, json=corps).json()["collaborateur"]

    assert inviter("suit@aimes.tg", TABLEAU, STATS)["sur_mesure"] is False
    assert inviter("mesure@aimes.tg", TABLEAU)["sur_mesure"] is True
    assert len(client.get(COLLABORATEURS, params={"role": role["id"]}).json()) == 2
    assert client.get(COLLABORATEURS, params={"role": "n-importe-quoi"}).json() == []
    assert [c["identifiant"] for c in client.get(COLLABORATEURS, params={"role": "super_admin"}).json()] == ["chef"]


def test_un_role_lu_avant_sa_modification_nest_pas_donne(
    client: TestClient, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama"))
    assert enregistrer(client, role, TABLEAU).status_code == 200

    assert donner(client, ama, role["id"], TABLEAU, STATS, role_version=role["version"]).status_code == 409
    corps = {"email": "x@aimes.tg", "prenom": "X", "nom": "Y", "role_id": role["id"], "droits": grille(TABLEAU, STATS)}
    assert client.post(COLLABORATEURS, json=corps | {"role_version": role["version"]}).status_code == 409


def test_des_droits_ecrits_par_lancienne_api_ne_sont_pas_ecrases(
    client: TestClient, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama"))
    donner(client, ama, role["id"], TABLEAU, STATS)
    en_base(
        lambda db: db.execute(
            delete(Permission).where(Permission.collaborateur_id == ama, Permission.module == "statistiques")
        )
    )

    assert enregistrer(client, role, TABLEAU, STATS, JOURNAL).status_code == 200

    etat = fiche(client, ama)
    assert etat["sur_mesure"] is True and etat["droits"] == grille(TABLEAU)


def test_un_revoque_ne_suit_plus_son_role(
    client: TestClient, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama"))
    donner(client, ama, role["id"], TABLEAU, STATS)
    client.post(f"{COLLABORATEURS}/{ama}/revoquer", json={"motif": MOTIF})

    assert enregistrer(client, role, TABLEAU).status_code == 200

    assert len(fiche(client, ama)["droits"]) == 2
    assert client.post(f"{COLLABORATEURS}/{ama}/revue").status_code == 409


@pytest.mark.parametrize("chemin", ["desactiver", "reactiver"])
def test_un_motif_avec_un_caractere_nul_est_refuse(client: TestClient, role: dict[str, Any], chemin: str) -> None:
    assert client.post(f"{ROLES}/{role['id']}/{chemin}", json={"motif": "a\x00bcd"}).status_code == 422


def test_un_auteur_retire_entre_temps_ne_modifie_rien(
    chef: Utilisateur, role: dict[str, Any], creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    ama = creer_collaborateur("ama")

    async def essai(db: AsyncSession) -> list[int]:
        profil = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == chef.id))
        compte = await db.get(Utilisateur, chef.id)
        cible = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == ama.id))
        assert profil and compte and cible
        acces = Acces(utilisateur=compte, collaborateur=profil)
        # Contrôlé au début de la requête, il perd son statut pendant l'attente d'un verrou.
        profil.super_admin = False
        await db.flush()
        statuts = []
        droits = DroitsEntree(version=1, droits=[], motif=MOTIF)
        modif = RoleModifEntree(nom="Veille", droits=grille(TABLEAU), motif=MOTIF, version=role["version"])
        for operation in (
            service.modifier_droits(db, acces, cible.id, droits, "ip"),
            service.changer_statut(db, acces, cible.id, StatutCompte.suspendu, MOTIF, "ip"),
            service_roles.modifier(db, acces, role["id"], modif, "ip"),
            service_roles.changer_actif(db, acces, role["id"], False, MOTIF, "ip"),
        ):
            with pytest.raises(Refus) as refus:
                await operation
            statuts.append(refus.value.statut)
        return statuts

    assert en_base(essai) == [403] * 4


# Concurrence : des sessions distinctes, sur la même boucle ----------------------------------------------------


def test_donner_un_role_pendant_quon_le_modifie_ne_laisse_pas_danciens_droits(
    client: TestClient,
    role: dict[str, Any],
    chef: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    ama = id_de(en_base, creer_collaborateur("ama"))

    async def course() -> list[Any]:
        async def acces(db: AsyncSession) -> Acces:
            profil = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == chef.id))
            compte = await db.get(Utilisateur, chef.id)
            assert profil and compte
            return Acces(utilisateur=compte, collaborateur=profil)

        async def donner_() -> Any:
            async with AsyncSession(moteur_test, expire_on_commit=False) as db:
                entree = DroitsEntree(
                    version=1, role_id=role["id"], role_version=1, droits=grille(TABLEAU, STATS), motif=MOTIF
                )
                return await service.modifier_droits(db, await acces(db), ama, entree, "ip")  # type: ignore[arg-type]

        async def modifier() -> Any:
            async with AsyncSession(moteur_test, expire_on_commit=False) as db:
                entree = RoleModifEntree(nom="Veille", droits=grille(TABLEAU), motif=MOTIF, version=role["version"])
                return await service_roles.modifier(db, await acces(db), role["id"], entree, "ip")

        return await asyncio.gather(donner_(), modifier(), return_exceptions=True)

    issues = asyncio.run(course())

    assert all(not isinstance(i, Exception) or isinstance(i, Refus) for i in issues), issues
    etat = fiche(client, ama)
    # Soit elle suit le rôle et a exactement ses droits, soit elle ne l'a pas reçu : jamais d'anciens droits.
    if etat["role_id"] is None:
        assert etat["droits"] == []
    else:
        assert etat["sur_mesure"] is False
        assert etat["droits"] == client.get(f"{ROLES}/{role['id']}").json()["droits"]


# Accès --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("methode", "chemin"),
    [
        ("GET", ROLES),
        ("POST", ROLES),
        ("GET", f"{ROLES}/{{id}}"),
        ("PUT", f"{ROLES}/{{id}}"),
        ("POST", f"{ROLES}/{{id}}/apercu"),
        ("POST", f"{ROLES}/{{id}}/desactiver"),
        ("POST", f"{ROLES}/{{id}}/reactiver"),
        ("PUT", f"{COLLABORATEURS}/{{id}}/compte"),
        ("POST", f"{COLLABORATEURS}/{{id}}/email"),
        ("POST", f"{COLLABORATEURS}/{{id}}/email/annuler"),
        ("POST", f"{COLLABORATEURS}/{{id}}/super-admin"),
        ("POST", f"{COLLABORATEURS}/{{id}}/super-admin/retirer"),
    ],
)
def test_tout_est_reserve_au_super_administrateur(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    creer_utilisateur: Callable[..., Any],
    en_base: Callable[..., Any],
    methode: str,
    chemin: str,
) -> None:
    tous = {(m, a.value) for m, (_, _, actions) in MODULES.items() for a in actions}
    moi = creer_collaborateur("national", droits=tous, double_auth=True)
    url = chemin.format(id=id_de(en_base, moi))
    anonyme = Navigateur(client)
    assert anonyme.request(methode, url, json={}).status_code == 401
    connecter_admin(client, "national")

    assert client.request(methode, url, json={}).status_code == 403
    assert len(journal(en_base, "acces_refuse")) == 1


def test_les_noms_reserves_et_dorigine_sont_normalises(en_base: Callable[..., Any]) -> None:
    roles = en_base(lambda db: db.scalars(select(RoleCollaborateur))).all()
    assert all(r.nom_normalise == normaliser(r.nom) for r in roles)
