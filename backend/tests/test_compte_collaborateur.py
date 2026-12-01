"""Compte d'un collaborateur (spec 059) : identité, e-mail confirmé. Partie critique (jetons, prise de compte)."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from app.admin import comptes_collaborateurs
from app.admin.models import ChangementEmail, Collaborateur, DoubleAuth, JournalAudit, Permission
from app.comptes.models import LienMotDePasse, Role, StatutCompte, Utilisateur
from app.courriel import envoi as courriel
from tests.conftest import MOT_DE_PASSE, Navigateur, code_totp, connecter_admin, moteur_test

COLLABORATEURS = "/api/admin/collaborateurs"
CONFIRMATION = "/api/courriel/confirmation"
MOTIF = "Changement demandé par téléphone"


@pytest.fixture
def courriels(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, str]]:
    boite: list[tuple[str, str, str]] = []

    async def envoyer(destinataire: str, sujet: str, texte: str, html: str | None = None) -> None:
        boite.append((destinataire, sujet, texte))

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    monkeypatch.setattr("app.comptes.oubli.envoyer", envoyer)
    return boite


@pytest.fixture
def chef(client: TestClient, creer_collaborateur: Callable[..., Any], courriels: list[Any]) -> Utilisateur:
    utilisateur = creer_collaborateur("chef", super_admin=True, double_auth=True)
    assert connecter_admin(client).status_code == 200
    return utilisateur


@pytest.fixture
def ama(chef: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]) -> str:
    return id_de(en_base, creer_collaborateur("ama", droits={("inscrits", "modifier")}, double_auth=True))


def id_de(en_base: Callable[..., Any], utilisateur: Utilisateur) -> str:
    requete = select(Collaborateur.id).where(Collaborateur.utilisateur_id == utilisateur.id)
    return str(en_base(lambda db: db.scalar(requete)))


def fiche(client: TestClient, identifiant: str) -> dict[str, Any]:
    return client.get(f"{COLLABORATEURS}/{identifiant}").json()


def compte(client: TestClient, identifiant: str, /, **champs: Any) -> Any:
    f = fiche(client, identifiant)
    corps = {c: f[c] for c in ("version", "prenom", "nom", "identifiant")} | {"motif": MOTIF} | champs
    return client.put(f"{COLLABORATEURS}/{identifiant}/compte", json=corps)


def liberer_code(en_base: Callable[..., Any]) -> None:
    """Le code du pas courant peut resservir : les tests n'attendent pas 30 secondes."""
    en_base(lambda db: db.execute(update(DoubleAuth).values(dernier_pas=None)))


def demander(
    client: TestClient, en_base: Callable[..., Any], identifiant: str, email: str = "neuf@aimes.tg", **c: Any
) -> Any:
    liberer_code(en_base)
    corps = {"version": fiche(client, identifiant)["version"], "email": email, "motif": MOTIF, "code": code_totp()}
    return client.post(f"{COLLABORATEURS}/{identifiant}/email", json=corps | c)


def jeton_de(texte: str) -> str:
    lien = next(mot for mot in texte.split() if "/courriel/confirmer" in mot)
    return parse_qs(urlsplit(lien.strip("()<>.")).query)["jeton"][0]


def confirmer(client: TestClient, jeton: str) -> int:
    return Navigateur(client).post(CONFIRMATION, json={"jeton": jeton}).status_code


def journal(en_base: Callable[..., Any], action: str) -> list[JournalAudit]:
    return en_base(lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action == action))).all()


def session_de(client: TestClient, en_base: Callable[..., Any], identifiant: str = "ama") -> Navigateur:
    liberer_code(en_base)
    navigateur = Navigateur(client)
    assert connecter_admin(navigateur, identifiant).status_code == 200  # type: ignore[arg-type]
    return navigateur


# Nom, prénom, identifiant -------------------------------------------------------------------------------------


def test_lidentite_change_sur_le_compte_et_le_profil(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    reponse = compte(client, ama, prenom="Amavi", identifiant="AMAVI.K")

    assert reponse.status_code == 200, reponse.text
    assert (reponse.json()["prenom"], reponse.json()["identifiant"]) == ("Amavi", "amavi.k")
    utilisateur = en_base(lambda db: db.scalar(select(Utilisateur).where(Utilisateur.identifiant == "amavi.k")))
    assert utilisateur.prenom == "Amavi"
    ((destinataire, _, texte),) = courriels
    assert destinataire == "ama@aimes.tg" and "amavi.k" in texte and MOTIF not in texte
    (ligne,) = journal(en_base, "collaborateur_compte_modifie")
    assert ligne.details["avant"] == {"prenom": "Jean", "identifiant": "ama"}
    assert ligne.details["motif"] == MOTIF
    assert session_de(client, en_base, "amavi.k").get("/api/admin/moi").status_code == 200


def test_changer_le_nom_seul_nenvoie_rien(client: TestClient, ama: str, courriels: list[Any]) -> None:
    assert compte(client, ama, nom="Agbo").status_code == 200
    assert courriels == []


@pytest.mark.parametrize(
    ("champs", "statut"),
    [
        ({"identifiant": "chef"}, 409),
        ({"identifiant": "a b"}, 422),
        ({"identifiant": None}, 422),
        ({"prenom": " "}, 422),
        ({"nom": "a\x00b"}, 422),
        ({"motif": "a"}, 422),
        ({"version": 99}, 409),
        ({}, 422),
    ],
)
def test_une_identite_invalide_est_refusee(client: TestClient, ama: str, champs: dict[str, Any], statut: int) -> None:
    assert compte(client, ama, **champs).status_code == statut
    assert fiche(client, ama)["version"] == 1


def test_le_super_administrateur_modifie_sa_propre_identite(
    client: TestClient, chef: Utilisateur, en_base: Callable[..., Any]
) -> None:
    assert compte(client, id_de(en_base, chef), nom="Agbo").status_code == 200
    assert client.get("/api/admin/moi").json()["nom"] == "Agbo"


def test_une_panne_de_courriel_ne_bloque_pas_lidentifiant(
    client: TestClient, ama: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def panne(*_: Any, **__: Any) -> None:
        raise courriel.EnvoiImpossible

    monkeypatch.setattr(courriel, "envoyer", panne)
    assert compte(client, ama, identifiant="amavi").status_code == 200


# E-mail d'un compte activé ------------------------------------------------------------------------------------


def test_rien_ne_change_avant_la_confirmation(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    navigateur = session_de(client, en_base)

    reponse = demander(client, en_base, ama, " Neuf@Aimes.TG ")

    assert reponse.status_code == 200, reponse.text
    assert [c[0] for c in courriels] == ["neuf@aimes.tg", "ama@aimes.tg"]
    jeton = jeton_de(courriels[0][2])
    assert jeton not in courriels[1][2] and "neuf@aimes.tg" not in courriels[1][2]
    detail = fiche(client, ama)
    assert detail["email"] == "ama@aimes.tg" and detail["email_en_attente"]["email"] == "neuf@aimes.tg"
    assert navigateur.get("/api/admin/moi").status_code == 200
    lu = Navigateur(client).post(f"{CONFIRMATION}/info", json={"jeton": jeton})
    assert lu.json() == {"prenom": "Jean", "email": "neuf@aimes.tg"} and lu.headers["Cache-Control"] == "no-store"
    assert fiche(client, ama)["email"] == "ama@aimes.tg"
    for ligne in en_base(lambda db: db.scalars(select(JournalAudit))).all():
        assert jeton not in str(ligne.details)


def test_la_confirmation_remplace_ladresse_une_seule_fois(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    navigateur = session_de(client, en_base)
    client.post(f"{COLLABORATEURS}/{ama}/lien-mot-de-passe", json={"motif": MOTIF})
    courriels.clear()
    demander(client, en_base, ama)
    jeton = jeton_de(courriels[0][2])

    assert confirmer(client, jeton) == 204

    assert fiche(client, ama)["email"] == "neuf@aimes.tg" and fiche(client, ama)["email_en_attente"] is None
    assert navigateur.get("/api/admin/moi").status_code == 401
    assert all(lien.remplace_le for lien in en_base(lambda db: db.scalars(select(LienMotDePasse))).all())
    assert confirmer(client, jeton) == 410
    (ligne,) = journal(en_base, "collaborateur_email_change")
    assert (ligne.details["avant"], ligne.details["apres"]) == ("ama@aimes.tg", "neuf@aimes.tg")
    connexion = {"identifiant": "neuf@aimes.tg", "mot_de_passe": MOT_DE_PASSE}
    assert Navigateur(client).post("/api/comptes/connexion", json=connexion).status_code == 200


@pytest.mark.parametrize("code", ["000000", "abcdef"])
def test_sans_code_juste_rien_ne_part(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any], code: str
) -> None:
    assert demander(client, en_base, ama, code=code).status_code == 422
    assert courriels == [] and fiche(client, ama)["email_en_attente"] is None


def test_les_codes_faux_comptent_dans_la_limite(client: TestClient, ama: str, en_base: Callable[..., Any]) -> None:
    for _ in range(5):
        assert demander(client, en_base, ama, code="000000").status_code == 422
    assert demander(client, en_base, ama).status_code == 429


@pytest.mark.parametrize("email", ["chef@aimes.tg", "prof@ecole.tg", "invite@aimes.tg"])
def test_une_adresse_prise_est_refusee(
    client: TestClient, ama: str, creer_utilisateur: Callable[..., Any], en_base: Callable[..., Any], email: str
) -> None:
    creer_utilisateur("prof", Role.encadreur, email="prof@ecole.tg")
    client.post(COLLABORATEURS, json={"email": "invite@aimes.tg", "prenom": "I", "nom": "V"})

    assert demander(client, en_base, ama, email).status_code == 409


@pytest.mark.parametrize(("email", "statut"), [("ama@aimes.tg", 422), ("pas une adresse", 422)])
def test_une_adresse_invalide_est_refusee(
    client: TestClient, ama: str, en_base: Callable[..., Any], email: str, statut: int
) -> None:
    assert demander(client, en_base, ama, email).status_code == statut


def test_une_adresse_prise_entre_temps_est_refusee_a_la_confirmation(
    client: TestClient,
    ama: str,
    courriels: list[Any],
    creer_utilisateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    demander(client, en_base, ama)
    creer_utilisateur("prof", Role.encadreur, email="neuf@aimes.tg")

    assert confirmer(client, jeton_de(courriels[0][2])) == 409
    assert fiche(client, ama)["email"] == "ama@aimes.tg"


@pytest.mark.parametrize("echec", [1, 2])
def test_si_lun_des_deux_emails_ne_part_pas_rien_nest_demande(
    client: TestClient, ama: str, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch, echec: int
) -> None:
    textes: list[str] = []

    async def envoyer(destinataire: str, sujet: str, texte: str, html: str | None = None) -> None:
        textes.append(texte)
        if len(textes) == echec:
            raise courriel.EnvoiImpossible

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    assert demander(client, en_base, ama).status_code == 503
    assert fiche(client, ama)["email_en_attente"] is None
    assert confirmer(client, jeton_de(textes[0])) == 410


def test_un_nouveau_lien_remplace_lancien(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    demander(client, en_base, ama, "un@aimes.tg")
    demander(client, en_base, ama, "deux@aimes.tg")

    assert confirmer(client, jeton_de(courriels[0][2])) == 410
    assert confirmer(client, jeton_de(courriels[2][2])) == 204
    assert fiche(client, ama)["email"] == "deux@aimes.tg"


@pytest.mark.parametrize("cas", ["expire", "annule", "suspendu", "reactive", "fin", "sans_2fa", "inconnu"])
def test_un_lien_perime_ne_marche_pas(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any], cas: str
) -> None:
    demander(client, en_base, ama)
    jeton = jeton_de(courriels[0][2])
    passe = datetime.now(UTC) - timedelta(minutes=1)
    motif = {"motif": MOTIF}
    if cas == "expire":
        en_base(lambda db: db.execute(update(ChangementEmail).values(expire_le=passe)))
        assert fiche(client, ama)["email_en_attente"] is None
    elif cas == "annule":
        assert client.post(f"{COLLABORATEURS}/{ama}/email/annuler", json=motif).status_code == 200
        assert client.post(f"{COLLABORATEURS}/{ama}/email/annuler", json=motif).status_code == 409
    elif cas in ("suspendu", "reactive"):
        client.post(f"{COLLABORATEURS}/{ama}/suspendre", json=motif)
        if cas == "reactive":
            client.post(f"{COLLABORATEURS}/{ama}/reactiver", json=motif)
    elif cas == "fin":
        en_base(lambda db: db.execute(update(Collaborateur).where(Collaborateur.id == ama).values(fin_acces=passe)))
    elif cas == "sans_2fa":
        assert client.post(f"{COLLABORATEURS}/{ama}/double-auth/reinitialiser", json=motif).status_code == 200
    else:
        jeton = "x" * 43

    assert Navigateur(client).post(f"{CONFIRMATION}/info", json={"jeton": jeton}).status_code == 410
    assert confirmer(client, jeton) == 410
    assert fiche(client, ama)["email"] == "ama@aimes.tg"


def test_apres_un_changement_la_double_auth_est_protegee_24_heures(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    demander(client, en_base, ama)
    confirmer(client, jeton_de(courriels[0][2]))
    url = f"{COLLABORATEURS}/{ama}/double-auth/reinitialiser"
    assert fiche(client, ama)["double_auth_protegee_jusqu_au"]

    assert client.post(url, json={"motif": MOTIF}).status_code == 409
    assert demander(client, en_base, ama, "autre@aimes.tg").status_code == 409

    passe = datetime.now(UTC) - timedelta(hours=25)
    en_base(lambda db: db.execute(update(Collaborateur).where(Collaborateur.id == ama).values(email_change_le=passe)))
    assert client.post(url, json={"motif": MOTIF}).status_code == 200
    # Sans double authentification alors que ses droits l'exigent, la nouvelle adresse suffirait à prendre le compte.
    assert demander(client, en_base, ama, "autre@aimes.tg").status_code == 409


def test_un_collaborateur_sans_droit_sensible_peut_changer_sans_double_auth(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    en_base(lambda db: db.execute(Permission.__table__.delete()))
    en_base(lambda db: db.execute(DoubleAuth.__table__.delete().where(DoubleAuth.utilisateur_id != None)))
    # L'auteur, lui, garde la sienne.
    from tests.conftest import SECRET_TOTP

    async def rendre(db: Any) -> None:
        from app.config import settings

        chef_id = await db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == "chef"))
        secret = settings.fernet().encrypt(SECRET_TOTP.encode()).decode()
        db.add(DoubleAuth(utilisateur_id=chef_id, secret_chiffre=secret, active_le=datetime.now(UTC)))

    en_base(rendre)
    assert demander(client, en_base, ama).status_code == 200


@pytest.mark.parametrize("statut", [StatutCompte.suspendu, StatutCompte.revoque])
def test_un_compte_inactif_ne_change_pas_dadresse(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any], statut: StatutCompte
) -> None:
    en_base(lambda db: db.execute(update(Utilisateur).where(Utilisateur.identifiant == "ama").values(statut=statut)))
    assert demander(client, en_base, ama).status_code == 409
    assert courriels == []


def test_le_super_administrateur_change_sa_propre_adresse(
    client: TestClient, chef: Utilisateur, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    moi = id_de(en_base, chef)
    assert demander(client, en_base, moi).status_code == 200
    assert confirmer(client, jeton_de(courriels[0][2])) == 204
    assert client.get("/api/admin/moi").status_code == 401


def test_deux_confirmations_simultanees_nen_font_quune(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    from sqlalchemy.ext.asyncio import AsyncSession

    demander(client, en_base, ama)
    jeton = jeton_de(courriels[0][2])

    async def course() -> list[Any]:
        async def une() -> None:
            async with AsyncSession(moteur_test, expire_on_commit=False) as db:
                await comptes_collaborateurs.confirmer(db, jeton, "ip")

        return await asyncio.gather(une(), une(), return_exceptions=True)

    issues = asyncio.run(course())
    assert sorted(type(i).__name__ for i in issues) == ["LienInvalide", "NoneType"]


SENSIBLE = [{"module": "inscrits", "action": "modifier"}]


def droits(client: TestClient, identifiant: str, liste: list[dict[str, str]], **champs: Any) -> Any:
    corps = {"version": fiche(client, identifiant)["version"], "droits": liste, "motif": MOTIF} | champs
    return client.put(f"{COLLABORATEURS}/{identifiant}/permissions", json=corps)


def test_reinitialiser_puis_changer_ladresse_ne_prend_pas_le_compte(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    # L'ordre inverse : retirer les droits sensibles, réinitialiser, puis changer l'adresse.
    assert droits(client, ama, []).status_code == 200
    assert client.post(f"{COLLABORATEURS}/{ama}/double-auth/reinitialiser", json={"motif": MOTIF}).status_code == 200
    assert [c[0] for c in courriels] == ["ama@aimes.tg"]  # la personne est prévenue

    assert demander(client, en_base, ama).status_code == 409


def test_apres_un_changement_dadresse_aucun_droit_sensible_nest_rendu(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    ama_compte = select(Utilisateur.id).where(Utilisateur.identifiant == "ama").scalar_subquery()
    droits(client, ama, [])
    # Elle n'a jamais eu de double authentification, et ses droits ne l'exigent plus.
    en_base(lambda db: db.execute(delete(DoubleAuth).where(DoubleAuth.utilisateur_id == ama_compte)))
    demander(client, en_base, ama)
    assert confirmer(client, jeton_de(courriels[0][2])) == 204

    assert droits(client, ama, SENSIBLE).status_code == 409
    roles = client.get("/api/admin/catalogue").json()["roles"]
    analyste = next(r for r in roles if r["libelle"] == "Analyste")
    suit = droits(client, ama, analyste["droits"], role_id=analyste["id"], role_version=analyste["version"])
    assert suit.json()["sur_mesure"] is False
    grille = analyste["droits"] + SENSIBLE
    corps = {"nom": "Analyste", "droits": grille, "motif": MOTIF, "version": analyste["version"], "suiveurs": [ama]}
    assert client.put(f"/api/admin/roles/{analyste['id']}", json=corps).status_code == 409
    en_base(
        lambda db: db.execute(
            update(Collaborateur)
            .where(Collaborateur.id == ama)
            .values(email_change_le=datetime.now(UTC) - timedelta(hours=25))
        )
    )
    assert droits(client, ama, SENSIBLE).status_code == 200


def test_un_lien_ne_revit_pas_quand_lacces_est_prolonge(
    client: TestClient, ama: str, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    demander(client, en_base, ama)
    passe = datetime.now(UTC) - timedelta(minutes=1)
    en_base(lambda db: db.execute(update(Collaborateur).where(Collaborateur.id == ama).values(fin_acces=passe)))

    assert droits(client, ama, SENSIBLE).status_code == 200

    assert confirmer(client, jeton_de(courriels[0][2])) == 410


def test_linvitation_qui_ne_part_pas_est_signalee(
    client: TestClient, chef: Utilisateur, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    corps = {"email": "faute@aimes.tg", "prenom": "Ama", "nom": "Kodom"}
    identifiant = client.post(COLLABORATEURS, json=corps).json()["collaborateur"]["id"]

    async def panne(*_: Any, **__: Any) -> None:
        raise courriel.EnvoiImpossible

    monkeypatch.setattr(courriel, "envoyer", panne)
    assert demander(client, en_base, identifiant, "juste@aimes.tg").status_code == 200
    detail = fiche(client, identifiant)
    assert (detail["email"], detail["invitation_envoi"]) == ("juste@aimes.tg", "echec")


# E-mail d'un invité ---------------------------------------------------------------------------------------------


def test_lemail_dun_invite_change_et_une_nouvelle_invitation_remplace_lancienne(
    client: TestClient, chef: Utilisateur, courriels: list[Any], en_base: Callable[..., Any]
) -> None:
    invite = {"email": "faute@aimes.tg", "prenom": "Ama", "nom": "Kodom"}
    identifiant = client.post(COLLABORATEURS, json=invite).json()["collaborateur"]["id"]

    assert demander(client, en_base, identifiant, "juste@aimes.tg").status_code == 200

    assert [c[0] for c in courriels] == ["faute@aimes.tg", "juste@aimes.tg"]
    jetons = [next(m for m in c[2].split() if "jeton=" in m).split("jeton=")[1] for c in courriels]
    info = [client.post("/api/activation/info", json={"jeton": j}) for j in jetons]
    assert [r.status_code for r in info] == [404, 200] and info[1].json()["email"] == "juste@aimes.tg"
    assert compte(client, identifiant, identifiant="trop.tot").status_code == 422
    assert compte(client, identifiant, prenom="Amavi").json()["prenom"] == "Amavi"
