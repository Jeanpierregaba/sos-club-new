"""Mot de passe des collaborateurs (spec 055) : un super-administrateur envoie un lien, un collaborateur change le sien.
Partie critique (comptes, jetons), écrite avant le code."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin import collaborateurs
from app.admin.dependances import Acces
from app.admin.models import Collaborateur, EtapeDoubleAuth, JournalAudit
from app.comptes import motdepasse, oubli, service
from app.comptes.models import LienMotDePasse, Session, StatutCompte, Utilisateur
from app.courriel import envoi as courriel
from tests.conftest import MOT_DE_PASSE, Navigateur, code_totp, connecter_admin, moteur_test

OUBLI = "/api/comptes/mot-de-passe-oublie"
MOTIF = {"motif": "Mot de passe oublié, vu avec elle par téléphone."}
NOUVEAU = "un-nouveau-secret"


@pytest.fixture
def courriels(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, str]]:
    boite: list[tuple[str, str, str]] = []

    async def envoyer(destinataire: str, sujet: str, texte: str, html: str | None = None) -> None:
        boite.append((destinataire, sujet, texte))

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    monkeypatch.setattr("app.comptes.oubli.envoyer", envoyer)
    return boite


@pytest.fixture
def chef(client: TestClient, creer_collaborateur: Callable[..., Any]) -> Utilisateur:
    utilisateur = creer_collaborateur("chef", super_admin=True, double_auth=True)
    assert connecter_admin(client).status_code == 200
    return utilisateur


@pytest.fixture
def ama(creer_collaborateur: Callable[..., Any]) -> Utilisateur:
    return creer_collaborateur("ama", droits={("inscrits", "modifier")}, double_auth=True)


def profil(en_base: Callable[..., Any], utilisateur: Utilisateur) -> Collaborateur:
    return en_base(lambda db: db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == utilisateur.id)))


def envoyer(client: TestClient, en_base: Callable[..., Any], utilisateur: Utilisateur, **corps: Any) -> Any:
    chemin = f"/api/admin/collaborateurs/{profil(en_base, utilisateur).id}/lien-mot-de-passe"
    return client.post(chemin, json=corps or MOTIF)


def jeton_de(courriel_: tuple[str, str, str]) -> str:
    lien = next(mot for mot in courriel_[2].split() if "/mot-de-passe/nouveau" in mot)
    return parse_qs(urlsplit(lien.strip("()<>.")).query)["jeton"][0]


def choisir(client: TestClient, jeton: str, nouveau: str = NOUVEAU) -> Any:
    return Navigateur(client).post(f"{OUBLI}/choix", json={"jeton": jeton, "nouveau": nouveau})


def se_connecter(navigateur: Any, mot_de_passe: str, identifiant: str = "ama") -> Any:
    return navigateur.post("/api/comptes/connexion", json={"identifiant": identifiant, "mot_de_passe": mot_de_passe})


def ouvrir_session(client: TestClient) -> Navigateur:
    navigateur = Navigateur(client)
    etape = se_connecter(navigateur, MOT_DE_PASSE).json()
    code = code_totp()
    reponse = navigateur.post("/api/comptes/connexion/code", json={"jeton": etape["jeton"], "code": code})
    assert reponse.status_code == 200, reponse.text
    return navigateur


def changer(en_base: Callable[..., Any], utilisateur: Utilisateur, **champs: Any) -> None:
    en_base(lambda db: db.execute(update(Utilisateur).where(Utilisateur.id == utilisateur.id).values(**champs)))


def liens(en_base: Callable[..., Any]) -> list[LienMotDePasse]:
    return en_base(lambda db: db.scalars(select(LienMotDePasse).order_by(LienMotDePasse.cree_le))).all()


# Le lien envoyé par un super-administrateur -----------------------------------------------------------------------


def test_le_lien_part_au_collaborateur_et_lenvoi_est_au_journal(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    reponse = envoyer(client, en_base, ama)

    assert reponse.status_code == 200
    ((destinataire, _, texte),) = courriels
    assert destinataire == "ama@aimes.tg" and "30 minutes" in texte
    # Le motif reste interne.
    assert MOTIF["motif"] not in texte
    jeton = jeton_de(courriels[0])
    assert jeton not in reponse.text and "/mot-de-passe/nouveau" not in reponse.text
    (ligne,) = en_base(
        lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action == "collaborateur_lien_mot_de_passe"))
    ).all()
    assert ligne.auteur_id == chef.id and ligne.cible_id == str(profil(en_base, ama).id)
    assert ligne.details == MOTIF
    (lien,) = liens(en_base)
    assert jeton not in lien.jeton_hash and len(lien.jeton_hash) == 64


def test_le_mot_de_passe_actuel_marche_jusquau_choix(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    envoyer(client, en_base, ama)

    assert se_connecter(Navigateur(client), MOT_DE_PASSE).status_code == 200


def test_le_lien_change_le_mot_de_passe_coupe_les_sessions_et_garde_la_double_authentification(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    ouverte = ouvrir_session(client)
    envoyer(client, en_base, ama)
    jeton = jeton_de(courriels[0])

    assert Navigateur(client).post(f"{OUBLI}/verification", json={"jeton": jeton}).json() == {"valide": True}
    assert choisir(client, jeton).status_code == 204

    assert ouverte.get("/api/comptes/moi").status_code == 401
    assert se_connecter(Navigateur(client), MOT_DE_PASSE).status_code == 401
    navigateur = Navigateur(client)
    assert "jeton" in se_connecter(navigateur, NOUVEAU).json()
    assert navigateur.get("/api/comptes/moi").status_code == 401
    assert choisir(client, jeton, "encore-un-autre").status_code == 410


def test_une_etape_de_code_ouverte_avec_lancien_mot_de_passe_ne_sert_plus(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    navigateur = Navigateur(client)
    etape = se_connecter(navigateur, MOT_DE_PASSE).json()
    envoyer(client, en_base, ama)

    assert choisir(client, jeton_de(courriels[0])).status_code == 204

    code = code_totp()
    reponse = navigateur.post("/api/comptes/connexion/code", json={"jeton": etape["jeton"], "code": code})
    assert reponse.status_code == 401
    assert (
        en_base(lambda db: db.scalars(select(EtapeDoubleAuth).where(EtapeDoubleAuth.utilisateur_id == ama.id))).all()
        == []
    )


def test_seul_un_super_administrateur_envoie_le_lien(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    ama: Utilisateur,
    courriels: list,
    en_base: Callable[..., Any],
) -> None:
    from app.admin.catalogue import tous_les_droits

    assert envoyer(client, en_base, ama).status_code == 401
    creer_collaborateur("national", droits={(m, a.value) for m, a in tous_les_droits()}, double_auth=True)
    assert connecter_admin(client, "national").status_code == 200

    assert envoyer(client, en_base, ama).status_code == 403
    assert courriels == [] and liens(en_base) == []


def test_un_super_administrateur_ne_vise_pas_son_propre_compte(
    client: TestClient, chef: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    assert envoyer(client, en_base, chef).status_code == 403
    assert courriels == [] and liens(en_base) == []


def test_un_autre_super_administrateur_peut_recevoir_le_lien(
    client: TestClient,
    chef: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    courriels: list,
    en_base: Callable[..., Any],
) -> None:
    second = creer_collaborateur("second", super_admin=True, double_auth=True)

    assert envoyer(client, en_base, second).status_code == 200
    assert choisir(client, jeton_de(courriels[0])).status_code == 204


@pytest.mark.parametrize("statut", [StatutCompte.suspendu, StatutCompte.revoque])
def test_un_compte_inactif_ne_recoit_rien(
    client: TestClient,
    chef: Utilisateur,
    ama: Utilisateur,
    courriels: list,
    en_base: Callable[..., Any],
    statut: StatutCompte,
) -> None:
    changer(en_base, ama, statut=statut)

    assert envoyer(client, en_base, ama).status_code == 409
    assert courriels == [] and liens(en_base) == []


def test_un_acces_termine_ne_recoit_rien(
    client: TestClient, chef: Utilisateur, courriels: list, creer_collaborateur: Callable[..., Any], en_base: Any
) -> None:
    parti = creer_collaborateur("parti", fin_acces=datetime.now(UTC) - timedelta(days=1))

    assert envoyer(client, en_base, parti).status_code == 409
    assert courriels == []


def test_un_invite_ne_recoit_rien(client: TestClient, chef: Utilisateur, courriels: list) -> None:
    corps = {"email": "invitee@aimes.tg", "prenom": "Afi", "nom": "Kodom", "droits": []}
    invitee = client.post("/api/admin/collaborateurs", json=corps).json()["collaborateur"]
    courriels.clear()

    reponse = client.post(f"/api/admin/collaborateurs/{invitee['id']}/lien-mot-de-passe", json=MOTIF)

    assert reponse.status_code == 409 and courriels == []


def test_un_collaborateur_inconnu_est_introuvable(client: TestClient, chef: Utilisateur, courriels: list) -> None:
    inconnu = "00000000-0000-7000-8000-000000000000"

    assert client.post(f"/api/admin/collaborateurs/{inconnu}/lien-mot-de-passe", json=MOTIF).status_code == 404


def test_le_motif_est_obligatoire(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    assert envoyer(client, en_base, ama, motif="ab").status_code == 422
    assert courriels == []


def test_un_courriel_qui_ne_part_pas_ne_change_rien(
    client: TestClient,
    chef: Utilisateur,
    ama: Utilisateur,
    courriels: list,
    en_base: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    envoyer(client, en_base, ama)
    premier = jeton_de(courriels[0])

    async def panne(*_: Any, **__: Any) -> None:
        raise courriel.EnvoiImpossible

    monkeypatch.setattr(courriel, "envoyer", panne)
    monkeypatch.setattr("app.comptes.oubli.envoyer", panne)

    assert envoyer(client, en_base, ama).status_code == 503
    assert len(liens(en_base)) == 1
    journal = en_base(
        lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action == "collaborateur_lien_mot_de_passe"))
    ).all()
    assert len(journal) == 1
    # Le lien précédent, lui, sert toujours.
    assert choisir(client, premier).status_code == 204


def test_seul_le_dernier_lien_marche(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    envoyer(client, en_base, ama)
    envoyer(client, en_base, ama)
    ancien, recent = jeton_de(courriels[0]), jeton_de(courriels[1])

    assert choisir(client, ancien).status_code == 410
    assert choisir(client, recent).status_code == 204


def test_deux_envois_simultanes_laissent_un_seul_lien_utilisable(
    chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    async def un_envoi() -> None:
        async with AsyncSession(moteur_test, expire_on_commit=False) as db:
            assert await oubli.envoyer_a_un_collaborateur(db, ama.id)
            await db.commit()

    async def deux() -> None:
        await asyncio.gather(un_envoi(), un_envoi())

    asyncio.run(deux())

    assert len(liens(en_base)) == 2
    assert sum(lien.remplace_le is None for lien in liens(en_base)) == 1


def test_un_lien_expire_est_refuse(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    envoyer(client, en_base, ama)
    en_base(lambda db: db.execute(update(LienMotDePasse).values(expire_le=datetime.now(UTC) - timedelta(seconds=1))))

    assert choisir(client, jeton_de(courriels[0])).status_code == 410


@pytest.mark.parametrize("statut", [StatutCompte.suspendu, StatutCompte.revoque])
def test_un_compte_devenu_inactif_ne_peut_plus_choisir(
    client: TestClient,
    chef: Utilisateur,
    ama: Utilisateur,
    courriels: list,
    en_base: Callable[..., Any],
    statut: StatutCompte,
) -> None:
    envoyer(client, en_base, ama)
    changer(en_base, ama, statut=statut)

    assert choisir(client, jeton_de(courriels[0])).status_code == 410


def test_un_acces_termine_entre_temps_ne_peut_plus_choisir(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    envoyer(client, en_base, ama)
    en_base(
        lambda db: db.execute(
            update(Collaborateur)
            .where(Collaborateur.utilisateur_id == ama.id)
            .values(fin_acces=datetime.now(UTC) - timedelta(seconds=1))
        )
    )

    assert choisir(client, jeton_de(courriels[0])).status_code == 410


def test_un_compte_suspendu_puis_reactive_ne_retrouve_pas_son_lien(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    """Suspendre est la réponse à une messagerie compromise : le lien déjà reçu ne doit pas revivre."""
    envoyer(client, en_base, ama)
    chemin = f"/api/admin/collaborateurs/{profil(en_base, ama).id}"
    assert client.post(f"{chemin}/suspendre", json=MOTIF).status_code == 200
    assert client.post(f"{chemin}/reactiver", json=MOTIF).status_code == 200

    assert choisir(client, jeton_de(courriels[0])).status_code == 410


def test_la_demande_publique_reste_refusee_a_un_collaborateur(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    reponse = Navigateur(client).post(OUBLI, json={"email": "ama@aimes.tg"})
    inconnu = Navigateur(client).post(OUBLI, json={"email": "inconnu@exemple.tg"})

    assert (reponse.status_code, reponse.json()) == (inconnu.status_code, inconnu.json())
    assert courriels == [] and liens(en_base) == []


def test_la_demande_publique_nannule_pas_le_lien_de_lequipe(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    envoyer(client, en_base, ama)
    Navigateur(client).post(OUBLI, json={"email": "ama@aimes.tg"})

    assert choisir(client, jeton_de(courriels[0])).status_code == 204


# Un collaborateur change son propre mot de passe --------------------------------------------------------------------


def test_un_collaborateur_change_son_mot_de_passe(client: TestClient, ama: Utilisateur, en_base: Any) -> None:
    courante, autre = ouvrir_session(client), Navigateur(client)
    etape = se_connecter(autre, MOT_DE_PASSE).json()

    reponse = courante.post("/api/comptes/mot-de-passe", json={"actuel": MOT_DE_PASSE, "nouveau": NOUVEAU})

    assert reponse.status_code == 204
    assert courante.get("/api/comptes/moi").status_code == 200
    # L'étape « code » ouverte ailleurs avec l'ancien mot de passe tombe avec les autres sessions (code suivant :
    # celui du moment a déjà servi).
    code = code_totp(1)
    assert autre.post("/api/comptes/connexion/code", json={"jeton": etape["jeton"], "code": code}).status_code == 401
    assert se_connecter(Navigateur(client), MOT_DE_PASSE).status_code == 401
    assert se_connecter(Navigateur(client), NOUVEAU).status_code == 200


def test_un_mot_de_passe_actuel_faux_est_refuse_et_compte(client: TestClient, ama: Utilisateur) -> None:
    courante = ouvrir_session(client)
    faux = {"actuel": "pas-le-bon", "nouveau": NOUVEAU}

    codes = [courante.post("/api/comptes/mot-de-passe", json=faux).status_code for _ in range(6)]

    assert codes[0] == 400 and codes[-1] == 429


# Courses : une opération est suspendue au bon endroit, une autre passe pendant ce temps ---------------------------------


def en_session(fonction: Callable[[AsyncSession], Awaitable[Any]]) -> Awaitable[Any]:
    async def _executer() -> Any:
        async with AsyncSession(moteur_test, expire_on_commit=False) as db:
            return await fonction(db)

    return _executer()


async def super_admin(db: AsyncSession, chef: Utilisateur) -> Acces:
    profil_chef = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == chef.id))
    assert profil_chef
    return Acces(await db.get_one(Utilisateur, chef.id), profil_chef)


async def suspendre(chef: Utilisateur, id_profil: UUID) -> None:
    async def _suspendre(db: AsyncSession) -> None:
        acces = await super_admin(db, chef)
        await collaborateurs.changer_statut(db, acces, id_profil, StatutCompte.suspendu, MOTIF["motif"], "ip")

    await en_session(_suspendre)


def pendant_lenvoi(monkeypatch: pytest.MonkeyPatch, action: Callable[[], Awaitable[Any]]) -> None:
    """L'action s'exécute pendant l'envoi de l'e-mail, et doit finir sans attendre qu'il se termine."""

    async def envoyer_lentement(*_: Any, **__: Any) -> None:
        await asyncio.wait_for(action(), 3)

    monkeypatch.setattr("app.comptes.oubli.envoyer", envoyer_lentement)


def apres_verification(monkeypatch: pytest.MonkeyPatch, action: Callable[[], Awaitable[Any]]) -> None:
    """L'action s'exécute juste après la vérification d'un mot de passe, avant ce qui en découle."""
    vraie = service.verifier
    actions = [action]

    async def verifier(empreinte: str, mot_de_passe: str) -> bool:
        correct = await vraie(empreinte, mot_de_passe)
        if actions:
            await actions.pop()()
        return correct

    monkeypatch.setattr(service, "verifier", verifier)


@pytest.fixture
def lien_ouvert(en_base: Callable[..., Any], ama: Utilisateur) -> str:
    jeton = "j" * 43

    async def inserer(db: AsyncSession) -> None:
        db.add(
            LienMotDePasse(
                utilisateur_id=ama.id, jeton_hash=service.empreinte(jeton), expire_le=datetime.now(UTC) + oubli.DUREE
            )
        )

    en_base(inserer)
    return jeton


def choix(jeton: str) -> Awaitable[Any]:
    return en_session(lambda db: oubli.choisir(db, jeton, NOUVEAU, "ip"))


def mot_de_passe_est(en_base: Callable[..., Any], utilisateur: Utilisateur, attendu: str) -> bool:
    compte = en_base(lambda db: db.get(Utilisateur, utilisateur.id))
    return asyncio.run(motdepasse.verifier(compte.mot_de_passe_hash, attendu))


def test_suspendre_pendant_un_envoi_nattend_pas_et_le_lien_ne_marche_pas(
    chef: Utilisateur, ama: Utilisateur, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    id_profil = profil(en_base, ama).id
    pendant_lenvoi(monkeypatch, lambda: suspendre(chef, id_profil))

    with pytest.raises(oubli.CompteChangePendantLEnvoi):
        asyncio.run(en_session(lambda db: oubli.envoyer_a_un_collaborateur(db, ama.id)))
    assert liens(en_base) == []


def test_un_compte_change_pendant_lenvoi_est_dit_a_lauteur(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, en_base: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    """L'e-mail est parti : « il ne peut pas recevoir de lien » ferait croire le contraire."""
    id_profil = profil(en_base, ama).id
    pendant_lenvoi(monkeypatch, lambda: suspendre(chef, id_profil))

    reponse = envoyer(client, en_base, ama)

    assert reponse.status_code == 409
    assert "le lien reçu ne marchera pas" in reponse.json()["detail"]
    assert liens(en_base) == []


def test_la_demande_publique_nattend_pas_un_envoi_en_cours(
    chef: Utilisateur, ama: Utilisateur, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sinon son temps de réponse dirait que ce compte existe et qu'un lien est en train de partir."""
    pendant_lenvoi(monkeypatch, lambda: en_session(lambda db: oubli.demander(db, "ama@aimes.tg", "ip")))

    assert asyncio.run(en_session(lambda db: oubli.envoyer_a_un_collaborateur(db, ama.id))) is True


def test_la_demande_publique_ne_verrouille_jamais_un_collaborateur(
    ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    async def essayer() -> None:
        async with AsyncSession(moteur_test) as verrou:
            await verrou.execute(select(Utilisateur).where(Utilisateur.id == ama.id).with_for_update())
            await asyncio.wait_for(en_session(lambda db: oubli.demander(db, "ama@aimes.tg", "ip")), 3)

    asyncio.run(essayer())


def test_la_purge_et_un_changement_ne_sinterbloquent_pas(
    creer_encadreur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    """Un vieux lien jamais utilisé : `demander` le purge, un changement de mot de passe ne doit pas y toucher."""
    prof = creer_encadreur("prof")
    vieux = datetime.now(UTC) - timedelta(days=8)

    async def inserer(db: AsyncSession) -> None:
        db.add(
            LienMotDePasse(
                utilisateur_id=prof.id, jeton_hash="v" * 64, cree_le=vieux, expire_le=vieux + timedelta(minutes=30)
            )
        )

    en_base(inserer)

    async def essayer() -> None:
        async with AsyncSession(moteur_test, expire_on_commit=False) as autre:
            await autre.get(Utilisateur, prof.id, with_for_update={"key_share": True})
            await service.annuler_liens(autre, prof.id)
            # La purge des autres demandes n'attend pas celui qui tient le compte.
            await asyncio.wait_for(en_session(lambda db: oubli.demander(db, "inconnu@exemple.tg", "ip")), 3)

    asyncio.run(essayer())
    assert liens(en_base) == []


def test_changer_son_mot_de_passe_necrase_pas_celui_choisi_par_le_lien(
    ama: Utilisateur, lien_ouvert: str, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Le lien sert à reprendre un compte : qui a encore l'ancien mot de passe ne doit pas le reprendre à son tour."""
    apres_verification(monkeypatch, lambda: choix(lien_ouvert))

    async def changer_(db: AsyncSession) -> None:
        compte = await db.get_one(Utilisateur, ama.id)
        await service.changer_mot_de_passe(db, compte, MOT_DE_PASSE, "celui-de-lintrus", "jeton", "ip")

    with pytest.raises(service.MotDePasseIncorrect):
        asyncio.run(en_session(changer_))
    assert mot_de_passe_est(en_base, ama, NOUVEAU)


def test_une_connexion_en_cours_ne_survit_pas_au_choix_dun_mot_de_passe(
    ama: Utilisateur, lien_ouvert: str, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    apres_verification(monkeypatch, lambda: choix(lien_ouvert))

    with pytest.raises(service.IdentifiantsIncorrects):
        asyncio.run(en_session(lambda db: service.connecter(db, "ama", MOT_DE_PASSE, "ip", None)))
    assert en_base(lambda db: db.scalars(select(EtapeDoubleAuth))).all() == []


def test_une_connexion_en_cours_sans_double_authentification_nouvre_aucune_session(
    creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    simple = creer_collaborateur("simple")
    jeton = "s" * 43

    async def inserer(db: AsyncSession) -> None:
        db.add(
            LienMotDePasse(
                utilisateur_id=simple.id, jeton_hash=service.empreinte(jeton), expire_le=datetime.now(UTC) + oubli.DUREE
            )
        )

    en_base(inserer)
    apres_verification(monkeypatch, lambda: choix(jeton))

    with pytest.raises(service.IdentifiantsIncorrects):
        asyncio.run(en_session(lambda db: service.connecter(db, "simple", MOT_DE_PASSE, "ip", None)))
    assert en_base(lambda db: db.scalars(select(Session))).all() == []


def test_un_rehachage_ne_restaure_pas_lancien_mot_de_passe(
    ama: Utilisateur, lien_ouvert: str, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "doit_rehacher", lambda _: True)
    apres_verification(monkeypatch, lambda: choix(lien_ouvert))

    with pytest.raises(service.IdentifiantsIncorrects):
        asyncio.run(en_session(lambda db: service.connecter(db, "ama", MOT_DE_PASSE, "ip", None)))
    assert mot_de_passe_est(en_base, ama, NOUVEAU)


def test_un_rehachage_par_une_autre_connexion_ne_refuse_pas_la_bonne(
    ama: Utilisateur, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def rehacher(db: AsyncSession) -> None:
        compte = await db.get_one(Utilisateur, ama.id)
        compte.mot_de_passe_hash = await motdepasse.hacher(MOT_DE_PASSE)
        await db.commit()

    apres_verification(monkeypatch, lambda: en_session(rehacher))

    connexion = asyncio.run(en_session(lambda db: service.connecter(db, "ama", MOT_DE_PASSE, "ip", None)))
    assert connexion.jeton_etape


def test_une_connexion_en_cours_ne_survit_pas_a_une_suspension(
    chef: Utilisateur, ama: Utilisateur, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    id_profil = profil(en_base, ama).id
    apres_verification(monkeypatch, lambda: suspendre(chef, id_profil))

    with pytest.raises(service.CompteSuspendu):
        asyncio.run(en_session(lambda db: service.connecter(db, "ama", MOT_DE_PASSE, "ip", None)))
    assert (
        en_base(lambda db: db.scalars(select(EtapeDoubleAuth).where(EtapeDoubleAuth.utilisateur_id == ama.id))).all()
        == []
    )


@pytest.mark.parametrize("evenement", ["choix", "suspension"])
def test_un_code_en_cours_de_verification_nouvre_aucune_session(
    chef: Utilisateur, ama: Utilisateur, lien_ouvert: str, en_base: Callable[..., Any], evenement: str
) -> None:
    id_profil = profil(en_base, ama).id

    async def verifier_lentement(db: AsyncSession, utilisateur: Utilisateur, code: str) -> bool:
        await (choix(lien_ouvert) if evenement == "choix" else suspendre(chef, id_profil))
        return True

    async def se_connecter_(db: AsyncSession) -> None:
        etape = await service.connecter(db, "ama", MOT_DE_PASSE, "ip", None)
        assert etape.jeton_etape
        await service.connecter_avec_code(db, etape.jeton_etape, "123456", "ip", verifier_lentement, None)

    with pytest.raises(service.EtapeInvalide):
        asyncio.run(en_session(se_connecter_))
    assert en_base(lambda db: db.scalars(select(Session).where(Session.utilisateur_id == ama.id))).all() == []


# Les cas limites de la spec ---------------------------------------------------------------------------------------------


def test_un_super_administrateur_sans_double_authentification_est_refuse(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    ama: Utilisateur,
    courriels: list,
    en_base: Callable[..., Any],
) -> None:
    creer_collaborateur("chef", super_admin=True)
    assert connecter_admin(client).status_code == 200

    assert envoyer(client, en_base, ama).status_code == 403
    assert courriels == []


def test_sans_double_authentification_le_lien_suffit(
    client: TestClient, chef: Utilisateur, creer_collaborateur: Callable[..., Any], courriels: list, en_base: Any
) -> None:
    simple = creer_collaborateur("simple")
    envoyer(client, en_base, simple)
    assert choisir(client, jeton_de(courriels[0])).status_code == 204

    navigateur = Navigateur(client)
    assert se_connecter(navigateur, NOUVEAU, "simple").status_code == 200
    assert navigateur.get("/api/comptes/moi").status_code == 200


def test_pendant_la_maintenance_choisir_suit_sa_regle(
    client: TestClient, chef: Utilisateur, ama: Utilisateur, courriels: list, en_base: Callable[..., Any]
) -> None:
    envoyer(client, en_base, ama)
    maintenance = "/api/admin/maintenance"
    assert client.put(maintenance, json={"maintenance_active": True}).status_code == 200
    try:
        assert choisir(client, jeton_de(courriels[0])).status_code == 503
    finally:
        client.put(maintenance, json={"maintenance_active": False})

    assert choisir(client, jeton_de(courriels[0])).status_code == 204


def test_changer_son_mot_de_passe_coupe_une_session_ouverte_ailleurs(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    creer_collaborateur("simple")
    courante, ailleurs = Navigateur(client), Navigateur(client)
    for navigateur in (courante, ailleurs):
        assert se_connecter(navigateur, MOT_DE_PASSE, "simple").status_code == 200

    reponse = courante.post("/api/comptes/mot-de-passe", json={"actuel": MOT_DE_PASSE, "nouveau": NOUVEAU})

    assert reponse.status_code == 204
    assert courante.get("/api/comptes/moi").status_code == 200
    assert ailleurs.get("/api/comptes/moi").status_code == 401
