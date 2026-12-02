"""Articles de l'équipe nationale et article à la une (spec 061) : droits « Contenus », publication directe, relecture,
signature de l'équipe, retrait, republication, une, et lecture publique du magazine."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.admin.models import JournalAudit
from app.articles.models import ArticleALaUne
from app.notifications.models import Notification
from app.points.models import MouvementPoints
from tests.conftest import Navigateur, connecter_admin
from tests.test_moderation_decisions import FILE, MODERATION, auteur, champs, decider, soumettre

__all__ = ["auteur"]

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres]

ADMIN = "/api/admin/articles"
PUBLIC = "/api/articles"
MOTIF = "Retiré le temps de vérifier les chiffres."
UNE = {"une": "true"}

TABLEAU = {("tableau_de_bord", "consulter")}
REDACTION = {("contenus", "consulter"), ("contenus", "creer"), ("contenus", "modifier")}
TOUT = REDACTION | {("contenus", a) for a in ("soumettre", "approuver", "depublier")}


def collaborateur(
    client: TestClient, creer: Callable[..., Any], identifiant: str, droits: set[tuple[str, str]], **autres: Any
) -> Navigateur:
    creer(identifiant, droits=droits | TABLEAU, double_auth=True, **autres)
    navigateur = Navigateur(client)
    assert connecter_admin(navigateur, identifiant).status_code == 200  # type: ignore[arg-type]
    return navigateur


@pytest.fixture
def redacteur(client: TestClient, creer_collaborateur: Callable[..., Any]) -> Navigateur:
    """Un collaborateur national qui a tous les droits « Contenus »."""
    return collaborateur(client, creer_collaborateur, "redactrice", TOUT)


def brouillon(navigateur: Any, **autres: Any) -> dict[str, Any]:
    reponse = navigateur.post(ADMIN, json=champs(**autres))
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


def publier(navigateur: Any, article: dict[str, Any]) -> Any:
    return navigateur.post(f"{ADMIN}/{article['id']}/publier", json={"version": article["version"]})


def publie(navigateur: Any, **autres: Any) -> dict[str, Any]:
    reponse = publier(navigateur, brouillon(navigateur, **autres))
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def nombre(en_base: Callable[..., Any], modele: Any, *conditions: Any) -> int:
    return en_base(lambda db: db.scalar(select(func.count()).select_from(modele).where(*conditions)))


# Droits ---------------------------------------------------------------------------------------------------------


def test_sans_connexion_401_et_pour_un_eleve_403(client: TestClient, auteur: Navigateur) -> None:
    assert client.get(ADMIN).status_code == 401
    assert auteur.get(ADMIN).status_code == 403
    assert auteur.post(ADMIN, json=champs()).status_code == 403


@pytest.mark.parametrize(
    "droits, methode, chemin",
    [
        (set(), "GET", ""),
        ({("contenus", "consulter")}, "POST", ""),
        ({("contenus", "consulter"), ("contenus", "creer")}, "POST", "/{id}/publier"),
        ({("contenus", "consulter"), ("contenus", "creer")}, "POST", "/{id}/soumettre"),
        ({("contenus", "consulter"), ("contenus", "creer")}, "PATCH", "/{id}"),
        ({("contenus", "consulter"), ("contenus", "creer")}, "POST", "/{id}/retirer"),
        ({("contenus", "consulter"), ("contenus", "creer")}, "PUT", "/une"),
        ({("contenus", "consulter"), ("contenus", "creer")}, "DELETE", "/une"),
    ],
)
def test_chaque_route_exige_son_droit(
    client: TestClient,
    redacteur: Navigateur,
    creer_collaborateur: Callable[..., Any],
    droits: set[tuple[str, str]],
    methode: str,
    chemin: str,
) -> None:
    article = brouillon(redacteur)
    autre = collaborateur(client, creer_collaborateur, "limite", droits)
    corps = champs() | {"version": article["version"], "motif": MOTIF, "adresse": "x"}

    reponse = autre.request(methode, ADMIN + chemin.replace("{id}", article["id"]), json=corps)

    assert reponse.status_code == 403, reponse.text


def test_un_collaborateur_de_dre_na_pas_acces(client: TestClient, creer_collaborateur: Callable[..., Any]) -> None:
    regional = collaborateur(client, creer_collaborateur, "regional", TOUT, perimetre_dre="grand-lome")

    assert regional.get(ADMIN).status_code == 403
    assert regional.post(ADMIN, json=champs()).status_code == 403


def test_une_route_de_lequipe_ne_touche_pas_larticle_dun_eleve(redacteur: Navigateur, auteur: Navigateur) -> None:
    article = soumettre(auteur)

    assert redacteur.get(f"{ADMIN}/{article['id']}").status_code == 404
    assert publier(redacteur, article).status_code == 404


# Publication directe ----------------------------------------------------------------------------------------------


def test_publier_met_en_ligne_signe_de_lequipe_sans_points_et_journalise(
    client: TestClient, redacteur: Navigateur, en_base: Callable[..., Any]
) -> None:
    article = publie(redacteur)

    assert article["etat"] == "publie"
    lu = client.get(f"{PUBLIC}/{article['adresse']}").json()
    assert lu["signature"] == {
        "profil": "equipe",
        "nom": "Équipe nationale des Clubs Santé",
        "club": None,
        "fonction": None,
    }
    assert lu["nature"] == "equipe"
    assert "redactrice" not in str(lu).lower()
    assert nombre(en_base, MouvementPoints) == 0
    actions = en_base(lambda db: db.scalars(select(JournalAudit.action))).all()
    assert "article_equipe_approuve" in actions
    # Publier son propre article ne s'annonce pas à soi-même.
    assert nombre(en_base, Notification) == 0


def test_un_autre_collaborateur_modifie_larticle_de_lequipe(
    client: TestClient, redacteur: Navigateur, creer_collaborateur: Callable[..., Any]
) -> None:
    article = brouillon(redacteur)
    collegue = collaborateur(client, creer_collaborateur, "collegue", REDACTION)

    modifie = collegue.patch(
        f"{ADMIN}/{article['id']}", json=champs(titre="Un titre revu par la collègue") | {"version": article["version"]}
    )

    assert modifie.status_code == 200, modifie.text
    assert modifie.json()["champs"]["titre"] == "Un titre revu par la collègue"
    assert len(collegue.get(ADMIN).json()["articles"]) == 1


def test_une_revision_garde_ladresse_et_la_date(client: TestClient, redacteur: Navigateur) -> None:
    article = publie(redacteur)
    modifie = redacteur.patch(
        f"{ADMIN}/{article['id']}", json=champs(titre="Un autre titre tout neuf") | {"version": article["version"]}
    ).json()
    # Le texte publié reste en ligne pendant la préparation.
    assert client.get(f"{PUBLIC}/{article['adresse']}").json()["titre"] == champs()["titre"]

    republie = publier(redacteur, modifie).json()

    assert republie["adresse"] == article["adresse"]
    assert republie["publie_le"] == article["publie_le"]
    assert client.get(f"{PUBLIC}/{article['adresse']}").json()["titre"] == "Un autre titre tout neuf"


def test_rien_de_nouveau_a_publier(redacteur: Navigateur) -> None:
    article = publie(redacteur)

    assert publier(redacteur, article).status_code == 409


def test_verrou_de_version(redacteur: Navigateur) -> None:
    article = brouillon(redacteur)
    redacteur.patch(
        f"{ADMIN}/{article['id']}", json=champs(titre="Première modification") | {"version": article["version"]}
    )

    perime = redacteur.patch(f"{ADMIN}/{article['id']}", json=champs(titre="Seconde") | {"version": article["version"]})

    assert perime.status_code == 409


# Relecture ----------------------------------------------------------------------------------------------------------


def test_relecture_seul_contenus_approuver_decide(
    client: TestClient, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    gestionnaire = collaborateur(client, creer_collaborateur, "gestionnaire", REDACTION | {("contenus", "soumettre")})
    article = brouillon(gestionnaire)
    assert publier(gestionnaire, article).status_code == 403
    envoye = gestionnaire.post(f"{ADMIN}/{article['id']}/soumettre", json={"version": article["version"]})
    assert envoye.status_code == 200, envoye.text
    assert envoye.json()["etat"] == "en_attente"

    moderateur = collaborateur(client, creer_collaborateur, "moderateur", MODERATION)
    assert decider(moderateur, article["id"], "approuver").status_code == 403

    cheffe = collaborateur(client, creer_collaborateur, "cheffe", MODERATION | {("contenus", "approuver")})
    assert [c["id"] for c in cheffe.get(FILE).json()["contenus"]] == [article["id"]]
    assert decider(cheffe, article["id"], "approuver").status_code == 200

    lu = gestionnaire.get(f"{ADMIN}/{article['id']}").json()
    assert lu["etat"] == "publie"
    # Le gestionnaire est prévenu de la décision prise par un autre.
    assert nombre(en_base, Notification) == 1


def test_un_approbateur_publie_une_version_en_relecture(
    client: TestClient, redacteur: Navigateur, creer_collaborateur: Callable[..., Any]
) -> None:
    gestionnaire = collaborateur(client, creer_collaborateur, "gestionnaire", REDACTION | {("contenus", "soumettre")})
    article = brouillon(gestionnaire)
    envoye = gestionnaire.post(f"{ADMIN}/{article['id']}/soumettre", json={"version": article["version"]}).json()

    publie_ = publier(redacteur, envoye)

    assert publie_.status_code == 200, publie_.text
    assert publie_.json()["etat"] == "publie"


def test_reprendre_un_article_en_relecture(redacteur: Navigateur) -> None:
    article = brouillon(redacteur)
    envoye = redacteur.post(f"{ADMIN}/{article['id']}/soumettre", json={"version": article["version"]}).json()
    assert (
        redacteur.patch(f"{ADMIN}/{article['id']}", json=champs() | {"version": envoye["version"]}).status_code == 409
    )

    repris = redacteur.post(f"{ADMIN}/{article['id']}/reprendre", json={"version": envoye["version"]})

    assert repris.status_code == 200
    assert repris.json()["etat"] == "brouillon"


# Retrait, republication, suppression ---------------------------------------------------------------------------------


def test_retirer_puis_republier_a_la_meme_adresse(client: TestClient, redacteur: Navigateur) -> None:
    article = publie(redacteur)
    court = redacteur.post(f"{ADMIN}/{article['id']}/retirer", json={"version": article["version"], "motif": "court"})
    assert court.status_code == 422

    retire = redacteur.post(f"{ADMIN}/{article['id']}/retirer", json={"version": article["version"], "motif": MOTIF})

    assert retire.status_code == 200, retire.text
    assert retire.json()["etat"] == "depublie"
    assert client.get(f"{PUBLIC}/{article['adresse']}").status_code == 404
    assert client.get(PUBLIC).json()["total"] == 0

    republie = publier(redacteur, retire.json())
    assert republie.status_code == 200, republie.text
    assert republie.json()["adresse"] == article["adresse"]
    assert client.get(f"{PUBLIC}/{article['adresse']}").status_code == 200


def test_supprimer_un_brouillon_mais_pas_un_article_publie(redacteur: Navigateur) -> None:
    article = brouillon(redacteur)
    assert redacteur.delete(f"{ADMIN}/{article['id']}").status_code == 204

    en_ligne = publie(redacteur)
    assert redacteur.delete(f"{ADMIN}/{en_ligne['id']}").status_code == 409


def test_un_createur_desactive_ne_bloque_pas_la_publication(
    client: TestClient, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    from app.comptes.models import StatutCompte, Utilisateur

    ancienne = collaborateur(client, creer_collaborateur, "ancienne", TOUT)
    article = brouillon(ancienne)

    async def desactiver(db: Any) -> None:
        compte = await db.scalar(select(Utilisateur).where(Utilisateur.identifiant == "ancienne"))
        compte.statut = StatutCompte.suspendu
        await db.commit()

    en_base(desactiver)
    nouvelle = collaborateur(client, creer_collaborateur, "nouvelle", TOUT)

    assert publier(nouvelle, article).status_code == 200


# Commentaires ------------------------------------------------------------------------------------------------------------


def test_un_eleve_commente_un_article_de_lequipe(redacteur: Navigateur, auteur: Navigateur) -> None:
    article = publie(redacteur)

    reponse = auteur.post(
        f"/api/articles/{article['adresse']}/commentaires", json={"texte": "Merci pour ces conseils très utiles !"}
    )

    assert reponse.status_code in (200, 201), reponse.text


# À la une ------------------------------------------------------------------------------------------------------------


def test_la_une_par_defaut_est_le_dernier_publie(client: TestClient, redacteur: Navigateur) -> None:
    assert client.get(PUBLIC, params=UNE).json()["une"] is None
    premier = publie(redacteur, titre="Le premier article")
    second = publie(redacteur, titre="Le second article")

    lu = client.get(PUBLIC, params=UNE).json()

    assert lu["une"]["adresse"] == second["adresse"]
    assert [a["adresse"] for a in lu["articles"]] == [premier["adresse"]]
    assert lu["total"] == 2


def test_choisir_remplacer_et_retirer_la_une(
    client: TestClient, redacteur: Navigateur, en_base: Callable[..., Any]
) -> None:
    premier = publie(redacteur, titre="Le premier article")
    second = publie(redacteur, titre="Le second article")
    troisieme = publie(redacteur, titre="Le troisième article")

    assert redacteur.put(f"{ADMIN}/une", json={"adresse": premier["adresse"]}).status_code == 204
    lu = client.get(PUBLIC, params=UNE).json()
    assert lu["une"]["adresse"] == premier["adresse"]
    assert [a["adresse"] for a in lu["articles"]] == [troisieme["adresse"], second["adresse"]]
    assert redacteur.get(ADMIN).json()["une"]["adresse"] == premier["adresse"]

    assert redacteur.put(f"{ADMIN}/une", json={"adresse": second["adresse"]}).status_code == 204
    assert nombre(en_base, ArticleALaUne) == 1
    assert client.get(PUBLIC, params=UNE).json()["une"]["adresse"] == second["adresse"]
    # Avec un filtre d'axe, la une est le plus récent de l'axe.
    assert (
        client.get(PUBLIC, params=UNE | {"axe": "sante-environnement"}).json()["une"]["adresse"] == troisieme["adresse"]
    )

    assert redacteur.delete(f"{ADMIN}/une").status_code == 204
    assert client.get(PUBLIC, params=UNE).json()["une"]["adresse"] == troisieme["adresse"]


def test_une_inconnue_404_et_non_publiee_422(redacteur: Navigateur, auteur: Navigateur) -> None:
    assert redacteur.put(f"{ADMIN}/une", json={"adresse": "nulle-part"}).status_code == 404
    article = publie(redacteur)
    redacteur.post(f"{ADMIN}/{article['id']}/retirer", json={"version": article["version"], "motif": MOTIF})

    assert redacteur.put(f"{ADMIN}/une", json={"adresse": article["adresse"]}).status_code == 422


def test_larticle_dun_eleve_peut_etre_a_la_une_et_perd_sa_place_quand_il_est_depublie(
    client: TestClient,
    redacteur: Navigateur,
    auteur: Navigateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    article = soumettre(auteur)
    moderateur = collaborateur(client, creer_collaborateur, "moderateur", MODERATION)
    assert decider(moderateur, article["id"], "approuver").status_code == 200
    adresse = auteur.get(f"/api/mes-articles/{article['id']}").json()["adresse"]
    publie(redacteur, titre="Un article de l'équipe plus récent")

    assert redacteur.put(f"{ADMIN}/une", json={"adresse": adresse}).status_code == 204
    assert client.get(PUBLIC, params=UNE).json()["une"]["adresse"] == adresse

    assert decider(moderateur, article["id"], "depublier", MOTIF).status_code == 200
    assert nombre(en_base, ArticleALaUne) == 0
    assert client.get(PUBLIC, params=UNE).json()["une"]["titre"] == "Un article de l'équipe plus récent"


def test_taille_et_pages(client: TestClient, redacteur: Navigateur) -> None:
    for i in range(5):
        publie(redacteur, titre=f"Article numéro {i}")

    page1 = client.get(PUBLIC, params=UNE | {"taille": 2}).json()
    page3 = client.get(PUBLIC, params=UNE | {"taille": 2, "page": 3}).json()

    assert page1["une"]["titre"] == "Article numéro 4"
    assert [a["titre"] for a in page1["articles"]] == ["Article numéro 3", "Article numéro 2"]
    assert page1["pages"] == 2
    assert page3["une"] is None and page3["articles"] == []
    assert client.get(PUBLIC, params={"taille": 25}).status_code == 422


def test_le_catalogue_montre_contenus_disponible(client: TestClient, creer_collaborateur: Callable[..., Any]) -> None:
    creer_collaborateur(super_admin=True, double_auth=True)
    connecter_admin(client)

    modules = {m["id"]: m for m in client.get("/api/admin/catalogue").json()["modules"]}

    assert modules["contenus"]["disponible"] is True
    assert "Approuver" in modules["contenus"]["note"]


# Compléments de la relecture -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "methode, chemin",
    [("GET", "/{id}"), ("DELETE", "/{id}"), ("POST", "/{id}/reprendre"), ("DELETE", "/{id}/photos/{id}")],
)
def test_lire_supprimer_reprendre_et_photos_exigent_leur_droit(
    client: TestClient, redacteur: Navigateur, creer_collaborateur: Callable[..., Any], methode: str, chemin: str
) -> None:
    article = brouillon(redacteur)
    sans_droit = collaborateur(client, creer_collaborateur, "sans", set())

    reponse = sans_droit.request(
        methode, ADMIN + chemin.replace("{id}", article["id"]), json={"version": article["version"]}
    )

    assert reponse.status_code == 403


def test_retirer_du_site_exige_depublier_meme_avec_approuver(
    client: TestClient, redacteur: Navigateur, creer_collaborateur: Callable[..., Any]
) -> None:
    article = publie(redacteur)
    approbateur = collaborateur(client, creer_collaborateur, "approbateur", REDACTION | {("contenus", "approuver")})

    reponse = approbateur.post(f"{ADMIN}/{article['id']}/retirer", json={"version": article["version"], "motif": MOTIF})

    assert reponse.status_code == 403


def test_creation_et_modification_sont_journalisees(redacteur: Navigateur, en_base: Callable[..., Any]) -> None:
    article = brouillon(redacteur)
    redacteur.patch(f"{ADMIN}/{article['id']}", json=champs(titre="Un titre modifié") | {"version": article["version"]})

    actions = en_base(lambda db: db.scalars(select(JournalAudit.action))).all()

    assert {"article_equipe_cree", "article_equipe_modifie"} <= set(actions)


def test_rechoisir_la_meme_une_ne_change_rien(redacteur: Navigateur, en_base: Callable[..., Any]) -> None:
    article = publie(redacteur)
    redacteur.put(f"{ADMIN}/une", json={"adresse": article["adresse"]})

    assert redacteur.put(f"{ADMIN}/une", json={"adresse": article["adresse"]}).status_code == 204

    assert nombre(en_base, JournalAudit, JournalAudit.action == "article_a_la_une") == 1


def test_le_plafond_de_la_file_compte_les_articles_de_lequipe(
    client: TestClient, redacteur: Navigateur, creer_collaborateur: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import replace

    from app.moderation.types import TYPES

    monkeypatch.setitem(TYPES, "article_equipe", replace(TYPES["article_equipe"], max_en_attente=1))
    premier = brouillon(redacteur)
    redacteur.post(f"{ADMIN}/{premier['id']}/soumettre", json={"version": premier["version"]})
    collegue = collaborateur(client, creer_collaborateur, "collegue", TOUT)
    second = brouillon(collegue)

    reponse = collegue.post(f"{ADMIN}/{second['id']}/soumettre", json={"version": second["version"]})

    assert reponse.status_code == 409
