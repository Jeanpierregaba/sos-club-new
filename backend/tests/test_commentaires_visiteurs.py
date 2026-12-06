"""Commentaires des visiteurs (spec 065) : un visiteur confirmé commente comme les autres, sans points, signé
« Prénom I. · Visiteur » ; jamais son nom complet ni son e-mail en public."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.commentaires.service import ENVOIS_PAR_JOUR
from app.comptes.models import Role, Utilisateur
from app.moderation.models import Contenu
from tests.commentaires import (
    ARTICLES,
    MIENS,
    commenter,
    connecter,
    contenu,
    envoyer,
    lignes,
    moderateur,
    notifications,
    publics,
    publier_article,
)

pytestmark = pytest.mark.usefixtures("annuaire")

ADMIN = "/api/admin/commentaires"
EMAIL = "awa.koffi@exemple.tg"


@pytest.fixture
def scene(
    client: TestClient,
    creer_eleve: Callable[..., Utilisateur],
    creer_utilisateur: Callable[..., Utilisateur],
    creer_collaborateur: Callable[..., Any],
) -> Any:
    redactrice = creer_eleve()
    admin = moderateur(client, creer_collaborateur)
    adresse = publier_article(connecter(client, "eleve1"), admin)
    visiteur = creer_utilisateur(
        "awa.koffi", Role.visiteur, email=EMAIL, prenom="Awa", nom="Koffi", email_confirme_le=datetime.now(UTC)
    )
    return {
        "adresse": adresse,
        "redactrice": redactrice,
        "visiteur": visiteur,
        "navigateur": connecter(client, EMAIL),
        "admin": admin,
    }


def test_un_visiteur_commente_et_signe_prenom_initiale_visiteur(client: TestClient, scene: Any) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"], "Merci pour cet article, je le partage !")

    assert commentaire["etat"] == "publie"
    lus = publics(client, scene["adresse"]).json()["commentaires"]
    assert len(lus) == 1
    assert lus[0]["signature"]["profil"] == "visiteur"
    assert lus[0]["signature"]["nom"] == "Awa K."
    assert not lus[0]["signature"].get("club") and not lus[0]["signature"].get("fonction")
    brut = str(lus)
    assert "Koffi" not in brut and EMAIL not in brut


def test_un_visiteur_ne_gagne_aucun_point_et_le_redacteur_est_prevenu(scene: Any, en_base: Callable[..., Any]) -> None:
    avant = len(notifications(en_base, scene["redactrice"].id))
    envoyer(scene["navigateur"], scene["adresse"])

    assert lignes(en_base, scene["visiteur"].id) == []
    assert [n.type for n in notifications(en_base, scene["redactrice"].id)[avant:]] == ["article_commentaire"]


def test_afficher_son_club_est_ignore_pour_un_visiteur(client: TestClient, scene: Any) -> None:
    reponse = scene["navigateur"].post(
        f"/api/articles/{scene['adresse']}/commentaires", json={"texte": "Très utile, bravo.", "afficher_club": True}
    )

    assert reponse.status_code == 201, reponse.text
    assert publics(client, scene["adresse"]).json()["commentaires"][0]["signature"].get("club") is None


def test_les_garde_fous_s_appliquent_au_visiteur(scene: Any, en_base: Callable[..., Any]) -> None:
    navigateur, adresse = scene["navigateur"], scene["adresse"]

    assert commenter(navigateur, adresse, "Appelle-moi au 90 12 34 56 !").status_code == 422
    assert commenter(navigateur, adresse, "Premier avis.").status_code == 201
    assert commenter(navigateur, adresse, "Premier avis.").status_code == 200
    for i in range(2, ENVOIS_PAR_JOUR + 1):
        assert commenter(navigateur, adresse, f"Avis numéro {i}.").status_code == 201
    assert commenter(navigateur, adresse, "Un avis de trop.").status_code == 429


@pytest.mark.parametrize(("prenom", "nom"), [("  ", " "), ("  ", "Agbeko"), ("Edem", "   ")])
def test_signature_de_repli_sans_prenom_ou_sans_nom(
    client: TestClient, scene: Any, en_base: Callable[..., Any], prenom: str, nom: str
) -> None:
    async def vider(db: Any) -> None:
        compte = await db.get(Utilisateur, scene["visiteur"].id)
        compte.prenom, compte.nom = prenom, nom
        await db.commit()

    en_base(vider)
    envoyer(scene["navigateur"], scene["adresse"])

    signature = publics(client, scene["adresse"]).json()["commentaires"][0]["signature"]
    assert signature["nom"] == "Un visiteur"


def test_le_visiteur_retrouve_et_retire_ses_commentaires(
    client: TestClient, scene: Any, en_base: Callable[..., Any]
) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])

    miens = scene["navigateur"].get(MIENS).json()["commentaires"]
    assert [c["id"] for c in miens] == [commentaire["id"]]
    assert scene["navigateur"].delete(f"{MIENS}/{commentaire['id']}").status_code in {200, 204}
    assert publics(client, scene["adresse"]).json()["total"] == 0


def test_l_equipe_nationale_retire_et_la_dre_ne_voit_pas(
    client: TestClient, scene: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any]
) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])
    regional = moderateur(client, creer_collaborateur, "regional", perimetre_dre="grand-lome")
    motif = {"motif": "Propos hors sujet pour cet article."}

    assert regional.post(f"{ADMIN}/{commentaire['id']}/retirer", json=motif).status_code == 404
    assert scene["admin"].post(f"{ADMIN}/{commentaire['id']}/retirer", json=motif).status_code in {200, 204}
    assert contenu(en_base, commentaire["id"]).version_publiee_id is None
    assert publics(client, scene["adresse"]).json()["total"] == 0
    assert notifications(en_base, scene["visiteur"].id) != []


def test_un_visiteur_ne_redige_toujours_pas_d_article(scene: Any, en_base: Callable[..., Any]) -> None:
    reponse = scene["navigateur"].post(
        ARTICLES,
        json={"titre": "Mon article", "chapo": "Un chapo.", "texte": "Un texte.", "axe_code": "sante-environnement"},
    )

    assert reponse.status_code == 403
    auteurs = en_base(lambda db: db.scalars(select(Contenu.auteur_id).where(Contenu.type == "article")))
    assert scene["visiteur"].id not in list(auteurs)
