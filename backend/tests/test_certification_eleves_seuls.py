"""Spec 057 : la certification est réservée aux élèves. Les droits, puis la migration des acquis d'encadrants."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from app.certification import regles
from app.certification.models import BadgeObtenu, Certificat, EtatCertificat, PlaceReussie
from app.comptes.models import Role, Utilisateur
from app.encadreurs.models import EtatVerification
from app.notifications.models import Notification
from app.points import service as points
from app.points.models import MouvementPoints, Semestre
from app.quiz.models import EtatTentative, TentativeQuiz
from tests.certification import CERTIFICATION, badges, certificats, creer_parcours, mettre_a_jour
from tests.conftest import connecter_admin
from tests.quiz import DEBUT, QUIZ, Horloge, connecter, creer_quiz, figer_horloge, gains
from tests.test_ouverture_migration import configuration

AVANT = "a94e61c7d025"
MOTIF = "La certification Génie Imhotep est désormais réservée aux élèves."


@pytest.fixture
def heure(monkeypatch: pytest.MonkeyPatch) -> Horloge:
    return figer_horloge(monkeypatch)


@pytest.fixture
def encadreur(client: TestClient, creer_encadreur: Callable[..., Utilisateur]) -> Utilisateur:
    utilisateur = creer_encadreur("kofi")
    connecter(client, "kofi")
    return utilisateur


def _tentative(en_base: Callable[..., Any], joueur: Utilisateur, quiz_id: Any) -> TentativeQuiz:
    from app.quiz import parametres

    async def creer(db: AsyncSession) -> TentativeQuiz:
        p = await parametres.en_cours(db, "certification")
        tentative = TentativeQuiz(
            quiz_id=quiz_id, joueur_id=joueur.id, parametres_id=p.id, etat=EtatTentative.en_cours, jour=DEBUT.date(),
            commencee_le=DEBUT, derniere_activite=DEBUT,
        )  # fmt: skip
        db.add(tentative)
        await db.commit()
        await db.refresh(tentative)
        return tentative

    return en_base(creer)


# Les droits -------------------------------------------------------------------------------------------------------


def test_un_encadreur_verifie_ne_lit_pas_le_parcours(client: TestClient, encadreur: Utilisateur) -> None:
    reponse = client.get(CERTIFICATION)

    assert reponse.status_code == 403
    assert reponse.json()["detail"] == "La certification Génie Imhotep est réservée aux élèves des Clubs Santé."


def test_un_encadreur_ne_lance_ni_par_les_quiz_ni_par_les_jeux(
    client: TestClient, encadreur: Utilisateur, en_base: Callable[..., Any], heure: Horloge
) -> None:
    quiz = creer_parcours(en_base, places=[1])

    assert client.post(f"{QUIZ}/{quiz[1].id}/tentatives").status_code == 403
    # La porte des joueurs sans compte se ferme à tout compte connecté, encadreur compris.
    assert client.post(f"/api/jeux/quiz/{quiz[1].id}/tentatives").status_code == 409

    assert en_base(lambda db: db.scalar(select(func.count()).select_from(TentativeQuiz))) == 0


def test_une_partie_commencee_avant_la_regle_ne_continue_pas(
    client: TestClient, encadreur: Utilisateur, en_base: Callable[..., Any], heure: Horloge
) -> None:
    quiz = creer_parcours(en_base, places=[1])
    tentative = _tentative(en_base, encadreur, quiz[1].id)

    assert client.get(f"{QUIZ}/tentatives/{tentative.id}").status_code == 403
    assert client.post(f"{QUIZ}/tentatives/{tentative.id}/reponses", json={"rang": 1, "choix": 0}).status_code == 403
    assert en_base(lambda db: db.scalar(select(func.count()).select_from(PlaceReussie))) == 0
    [(etat, version)] = en_base(
        lambda db: db.execute(select(TentativeQuiz.etat, TentativeQuiz.derniere_activite))
    ).all()
    assert (etat, version) == (EtatTentative.en_cours, DEBUT)


def test_un_encadreur_non_verifie_est_refuse_partout(
    client: TestClient, creer_encadreur: Callable[..., Utilisateur], en_base: Callable[..., Any], heure: Horloge
) -> None:
    kofi = creer_encadreur("kofi", etat=EtatVerification.en_attente)
    connecter(client, "kofi")
    quiz = creer_parcours(en_base, places=[1])
    tentative = _tentative(en_base, kofi, quiz[1].id)

    for reponse in (
        client.get(CERTIFICATION),
        client.get(QUIZ),
        client.post(f"{QUIZ}/{quiz[1].id}/tentatives"),
        client.get(f"{QUIZ}/tentatives/{tentative.id}"),
        client.post(f"{QUIZ}/tentatives/{tentative.id}/reponses", json={"rang": 1, "choix": 0}),
    ):
        assert reponse.status_code == 403


def test_un_encadreur_joue_toujours_aux_quiz_des_jeux(
    client: TestClient, encadreur: Utilisateur, en_base: Callable[..., Any], heure: Horloge
) -> None:
    quiz = creer_quiz(en_base)

    assert client.get(QUIZ).status_code == 200
    assert client.post(f"{QUIZ}/{quiz.id}/tentatives").status_code == 201


@pytest.mark.parametrize("role", [Role.visiteur, Role.invite, Role.encadreur])
def test_seul_un_eleve_passe_la_certification(
    client: TestClient, creer_utilisateur: Callable[..., Utilisateur], role: Role
) -> None:
    creer_utilisateur("quidam", role, email="quidam@exemple.tg")
    connecter(client, "quidam")

    assert client.get(CERTIFICATION).status_code in (401, 403)


def test_rien_n_est_delivre_a_un_encadreur_aux_vingt_places(
    encadreur: Utilisateur, en_base: Callable[..., Any]
) -> None:
    from tests.certification import acquerir

    acquerir(en_base, encadreur, creer_parcours(en_base), range(1, 21))

    mettre_a_jour(en_base, encadreur)

    assert badges(en_base, encadreur.id) == []
    assert certificats(en_base, encadreur.id) == []
    assert gains(en_base, encadreur.id) == []


# Les acquis d'avant la règle ---------------------------------------------------------------------------------------


def _badge(en_base: Callable[..., Any], titulaire: Utilisateur) -> None:
    async def creer(db: AsyncSession) -> None:
        en_cours = await regles.en_cours(db)
        db.add(
            BadgeObtenu(
                utilisateur_id=titulaire.id, rang=1, nom="Ambassadeur Santé Junior", palier=4,
                regles_version=en_cours.version, obtenu_le=DEBUT,
            )
        )  # fmt: skip
        await db.commit()

    en_base(creer)


def test_aucun_badge_d_encadreur_ne_s_affiche(
    client: TestClient,
    creer_encadreur: Callable[..., Utilisateur],
    creer_eleve: Callable[..., Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    kofi, ama = creer_encadreur("kofi"), creer_eleve("ama")
    for personne in (kofi, ama):
        _badge(en_base, personne)
    connecter(client, "kofi")
    assert client.get(f"{CERTIFICATION}/acquis").json()["badges"] == []

    creer_collaborateur("chef", super_admin=True, double_auth=True)
    connecter_admin(client, "chef")
    assert len(client.get("/api/admin/certification/badges").json()["badges"]) == 1
    assert client.get(f"/api/admin/inscrits/{kofi.id}/certification").json()["badges"] == []
    assert len(client.get(f"/api/admin/inscrits/{ama.id}/certification").json()["badges"]) == 1
    tableau = client.get("/api/admin/tableau-de-bord").json()
    assert {i["id"]: i["valeur"] for i in tableau["indicateurs"]}["badges"] == 1


def test_un_certificat_d_encadreur_ne_se_reemet_pas_et_n_est_jamais_valide(
    client: TestClient,
    creer_encadreur: Callable[..., Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    kofi = creer_encadreur("kofi")
    # Délivré par l'ancienne version de l'API, entre la migration et son redémarrage.
    _certificat(en_base, kofi, "GI-AAAA-AAAA-AAAA", EtatCertificat.valide)
    assert client.get("/api/certificats/GI-AAAA-AAAA-AAAA").json()["etat"] == "revoque"
    connecter(client, "kofi")
    assert client.get(f"{CERTIFICATION}/certificat.pdf").status_code == 404

    creer_collaborateur("chef", super_admin=True, double_auth=True)
    connecter_admin(client, "chef")
    [certificat] = client.get("/api/admin/certification/certificats").json()["certificats"]
    refus = client.post(f"/api/admin/certification/certificats/{certificat['id']}/reemettre")
    assert refus.status_code == 409
    assert "réservée aux élèves" in refus.json()["detail"]


# La migration -----------------------------------------------------------------------------------------------------


def _certificat(
    en_base: Callable[..., Any], titulaire: Utilisateur, numero: str, etat: EtatCertificat, motif: str | None = None
) -> None:
    async def creer(db: AsyncSession) -> None:
        await db.execute(text("UPDATE bareme SET actif = true WHERE code = 'encadreur.certification'"))
        action = "eleve.certification" if titulaire.role is Role.eleve else "encadreur.certification"
        gain = await points.crediter(db, action, titulaire.id, f"certification:{titulaire.id}:essai")
        db.add(
            Certificat(
                numero=numero, utilisateur_id=titulaire.id, role=titulaire.role.value, titulaire_prenom="Jean",
                titulaire_nom="Kodjo", etat=etat, motif=motif, delivre_le=DEBUT, mouvement_id=gain.id if gain else None,
                decide_le=None if etat is EtatCertificat.valide else DEBUT,
            )
        )  # fmt: skip
        if etat is EtatCertificat.revoque and gain is not None:
            await points.annuler(db, gain)
        await db.execute(text("UPDATE bareme SET actif = false WHERE code = 'encadreur.certification'"))
        await db.commit()

    en_base(creer)


def _semestre(en_base: Callable[..., Any]) -> None:
    """Un semestre passé, dont le gain garde la trace, et un semestre en cours."""

    async def creer(db: AsyncSession) -> None:
        jour = points.aujourd_hui()
        db.add(Semestre(libelle="En cours", debut=jour - timedelta(days=10), fin=jour + timedelta(days=10)))
        await db.commit()

    en_base(creer)


def _total(en_base: Callable[..., Any], personne: Utilisateur) -> int:
    return en_base(
        lambda db: db.scalar(
            select(func.coalesce(func.sum(MouvementPoints.montant), 0)).where(
                MouvementPoints.utilisateur_id == personne.id
            )
        )
    )


async def _bareme(db: AsyncSession) -> list[Any]:
    lignes = await db.execute(
        text("SELECT actif, en_service, propose FROM bareme WHERE code = 'encadreur.certification'")
    )
    return [tuple(ligne) for ligne in lignes.all()]


@pytest.mark.eleves_membres
def test_la_migration_revoque_les_certificats_d_encadreurs_et_retire_leurs_points(
    client: TestClient,
    creer_eleve: Callable[..., Utilisateur],
    creer_encadreur: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    _semestre(en_base)
    kofi, yao, ama = creer_encadreur("kofi"), creer_encadreur("yao"), creer_eleve("ama")
    _certificat(en_base, kofi, "GI-AAAA-AAAA-AAAA", EtatCertificat.valide)
    _certificat(en_base, yao, "GI-BBBB-BBBB-BBBB", EtatCertificat.revoque, "Fraude constatée.")
    _certificat(en_base, ama, "GI-CCCC-CCCC-CCCC", EtatCertificat.valide)
    quiz = creer_parcours(en_base, places=[1])
    jeu = creer_quiz(en_base, titre="Un quiz des jeux")
    en_cours = {p.identifiant: _tentative(en_base, p, quiz[1].id).id for p in (kofi, ama)}
    en_jeu = _tentative(en_base, yao, jeu.id).id
    # Révoqué puis réémis : valide, mais son gain est déjà annulé.
    esi = creer_encadreur("esi")
    _certificat(en_base, esi, "GI-DDDD-DDDD-DDDD", EtatCertificat.revoque, "Nom à corriger.")
    en_base(
        lambda db: db.execute(
            text(
                "UPDATE certificat SET etat = 'valide', motif = NULL, decide_le = NULL WHERE numero = 'GI-DDDD-DDDD-DDDD'"
            )
        )
    )
    avant = {p.identifiant: _total(en_base, p) for p in (kofi, yao, ama, esi)}

    # Relancée : rien de plus, la seconde fois.
    for _ in range(2):
        command.downgrade(configuration(), AVANT)
        command.upgrade(configuration(), "head")

    async def lire(db: AsyncSession) -> dict[str, tuple[str, str | None]]:
        return {c.numero: (c.etat.value, c.motif) for c in (await db.scalars(select(Certificat))).all()}

    assert en_base(lire) == {
        "GI-AAAA-AAAA-AAAA": ("revoque", MOTIF),
        "GI-BBBB-BBBB-BBBB": ("revoque", "Fraude constatée."),
        "GI-CCCC-CCCC-CCCC": ("valide", None),
        "GI-DDDD-DDDD-DDDD": ("revoque", MOTIF),
    }
    assert _total(en_base, kofi) == avant["kofi"] - 1000
    assert _total(en_base, yao) == avant["yao"]
    assert _total(en_base, ama) == avant["ama"]
    assert _total(en_base, esi) == avant["esi"]
    origine, retrait = en_base(
        lambda db: db.scalars(
            select(MouvementPoints)
            .where(MouvementPoints.utilisateur_id == kofi.id, MouvementPoints.action == "encadreur.certification")
            .order_by(MouvementPoints.montant.desc())
        )
    ).all()
    assert origine.semestre_id is not None
    assert (retrait.montant, retrait.annule_id, retrait.semestre_id) == (-1000, origine.id, origine.semestre_id)
    etats = en_base(lambda db: db.execute(select(TentativeQuiz.id, TentativeQuiz.etat, TentativeQuiz.reussie))).all()
    assert {i: (e, r) for i, e, r in etats} == {
        en_cours["kofi"]: (EtatTentative.terminee, False),
        en_cours["ama"]: (EtatTentative.en_cours, None),
        en_jeu: (EtatTentative.en_cours, None),
    }
    avis = en_base(
        lambda db: db.scalars(
            select(Notification.utilisateur_id).where(Notification.type == "certification_revocation")
        )
    ).all()
    assert set(avis) == {kofi.id, esi.id} and len(avis) == 2
    assert en_base(_bareme) == [(False, False, False)]

    assert client.get("/api/certificats/GI-AAAA-AAAA-AAAA").json()["etat"] == "revoque"
    connecter(client, "kofi")
    assert client.get(f"{CERTIFICATION}/certificat.pdf").status_code == 404


def test_la_grille_ferme_la_ligne(en_base: Callable[..., Any]) -> None:
    assert en_base(_bareme) == [(False, False, False)]
