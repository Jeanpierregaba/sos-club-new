"""Qui crée, lit, écrit et anime un forum (spec 058). Un forum privé n'existe que pour son club."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.clubs.models import Adhesion, Club, EtatAdhesion, EtatClub, EtatRattachement, Rattachement
from app.comptes.models import StatutCompte, Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import EtatVerification
from tests.conftest import Navigateur
from tests.forums import (
    ADMIN,
    CLUB,
    MES,
    PUBLICS,
    SUJET,
    adherer,
    avis,
    connecter,
    contenu_du_forum,
    decider,
    dire,
    ecrire,
    equipe,
    exclure,
    lire,
    ouvrir,
    publier,
    rattacher,
    retirer,
    retirer_equipe,
    scene,
    signaler,
)

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def s(
    client: TestClient,
    creer_eleve: Any,
    creer_club: Any,
    creer_encadreur: Any,
    creer_collaborateur: Any,
    en_base: Any,
) -> dict[str, Any]:
    return scene(client, creer_eleve, creer_club, creer_encadreur, creer_collaborateur, en_base)


@pytest.fixture
def voisin(client: TestClient, s: Any, creer_eleve: Any, creer_club: Any, creer_encadreur: Any, en_base: Any) -> Any:
    """Le club d'un autre établissement, avec son encadreur et un membre."""
    president = creer_eleve("president2", "Yao des Savanes", dre="kara")
    club = creer_club(president, nom="Club voisin")
    encadreur = creer_encadreur("encadreur2", dre="kara", etablissement_id=club.etablissement_id)
    rattacher(en_base, encadreur, club)
    return {
        "nav_membre": connecter(client, "president2"),
        "nav_encadreur": connecter(client, "encadreur2"),
        "membre": president,
        "encadreur": encadreur,
        "club": club,
    }


@pytest.mark.parametrize("qui", ["nav_president", "nav_membre", "nav_exterieur", "admin"])
@pytest.mark.parametrize("visibilite", ["prive", "public"])
def test_seul_un_encadreur_cree_un_forum(s: Any, qui: str, visibilite: str) -> None:
    reponse = s[qui].post(MES, json=SUJET | {"visibilite": visibilite})
    assert reponse.status_code == 403, reponse.text


def test_un_visiteur_ne_cree_rien(client: TestClient, s: Any) -> None:
    assert Navigateur(client).post(MES, json=SUJET | {"visibilite": "prive"}).status_code == 401


def test_un_encadreur_en_attente_ou_sans_club_ne_cree_rien(client: TestClient, s: Any, creer_encadreur: Any) -> None:
    creer_encadreur("attente", etat=EtatVerification.en_attente)
    assert connecter(client, "attente").post(MES, json=SUJET | {"visibilite": "prive"}).status_code == 403
    creer_encadreur("sansclub")
    assert connecter(client, "sansclub").post(MES, json=SUJET | {"visibilite": "prive"}).status_code == 404


@pytest.mark.parametrize("etat", [EtatClub.suspendu, EtatClub.en_constitution])
def test_un_club_hors_service_n_ouvre_pas_de_forum(s: Any, en_base: Any, etat: EtatClub) -> None:
    en_base(lambda db: db.execute(update(Club).values(etat=etat)))
    reponse = s["nav_encadreur"].post(MES, json=SUJET | {"visibilite": "prive"})
    assert reponse.status_code == 403


def test_le_club_lit_et_ecrit_dans_son_forum_prive(s: Any) -> None:
    forum = ouvrir(s["nav_encadreur"])
    for qui in ("nav_membre", "nav_president", "nav_encadreur"):
        assert [f["id"] for f in s[qui].get(CLUB).json()["forums"]] == [forum["id"]]
        detail = s[qui].get(f"{CLUB}/{forum['id']}")
        assert detail.status_code == 200
        assert detail.headers["cache-control"] == "no-store"
        assert detail.json()["droits"] == {
            "ecrire": True,
            "signaler": True,
            "animer": qui == "nav_encadreur",
            "raison": None,
        }
        dire(s[qui], CLUB, forum["id"], f"Message de {qui}")
    assert len(lire(s["nav_membre"], CLUB, forum["id"])) == 3


@pytest.mark.parametrize("qui", ["visiteur", "exterieur", "membre_voisin", "encadreur_voisin", "moderateur", "demande"])
def test_un_forum_prive_n_existe_pas_hors_du_club(
    client: TestClient, s: Any, voisin: Any, creer_eleve: Any, en_base: Any, qui: str
) -> None:
    forum = ouvrir(s["nav_encadreur"])
    message = dire(s["nav_membre"], CLUB, forum["id"])
    if qui == "demande":
        eleve = creer_eleve("demande", "Afi demande", etablissement_id=s["club"].etablissement_id)
        adherer(en_base, eleve, s["club"], EtatAdhesion.en_attente_validation)
    nav = {
        "visiteur": lambda: Navigateur(client),
        "exterieur": lambda: s["nav_exterieur"],
        "membre_voisin": lambda: voisin["nav_membre"],
        "encadreur_voisin": lambda: voisin["nav_encadreur"],
        "moderateur": lambda: s["admin"],
        "demande": lambda: connecter(client, "demande"),
    }[qui]()
    attendu = {401} if qui == "visiteur" else {404}
    assert nav.get(f"{CLUB}/{forum['id']}").status_code in attendu
    assert nav.get(f"{CLUB}/{forum['id']}/messages").status_code in attendu
    assert ecrire(nav, CLUB, forum["id"]).status_code in attendu
    assert signaler(nav, CLUB, message).status_code in attendu
    assert nav.delete(f"{CLUB}/messages/{message}").status_code in attendu
    for route in ("clore", "rouvrir"):
        assert nav.post(f"{MES}/{forum['id']}/{route}").status_code in attendu
    assert nav.get(f"{MES}/{forum['id']}/animation").status_code in attendu
    assert retirer(nav, message).status_code in attendu
    assert exclure(nav, forum["id"], message).status_code in attendu
    # Les routes publiques ne le connaissent pas non plus, même pour son club.
    for public in (nav, s["nav_membre"], s["nav_encadreur"]):
        assert public.get(f"{PUBLICS}/{forum['id']}").status_code == 404
        assert public.get(f"{PUBLICS}/{forum['id']}/messages").status_code == 404
        assert public.get(PUBLICS).json()["total"] == 0
    liste = nav.get(CLUB)
    assert liste.status_code in attendu or liste.json()["total"] == 0


def test_un_membre_ne_fait_pas_le_travail_d_un_animateur(s: Any) -> None:
    forum = ouvrir(s["nav_encadreur"])
    message = dire(s["nav_membre"], CLUB, forum["id"])
    for nav in (s["nav_membre"], s["nav_president"]):
        assert nav.post(f"{MES}/{forum['id']}/clore").status_code == 404
        assert retirer(nav, message).status_code == 404
        assert exclure(nav, forum["id"], message).status_code == 404
        assert nav.put(f"{MES}/{forum['id']}", json=SUJET | {"version": 1}).status_code == 404
        assert nav.get(f"{MES}/{forum['id']}/animation").status_code == 404
        assert nav.get(ADMIN).status_code in (401, 403)


def test_un_membre_retire_perd_l_acces_aussitot(s: Any, en_base: Any) -> None:
    forum = ouvrir(s["nav_encadreur"])
    en_base(
        lambda db: db.execute(
            update(Adhesion).where(Adhesion.eleve_id == s["membre"].id).values(etat=EtatAdhesion.retiree)
        )
    )
    assert s["nav_membre"].get(f"{CLUB}/{forum['id']}").status_code == 404
    assert ecrire(s["nav_membre"], CLUB, forum["id"]).status_code == 404


def test_un_encadreur_detache_perd_l_acces_aussitot(s: Any, creer_encadreur: Any, en_base: Any, client: Any) -> None:
    collegue = creer_encadreur("collegue", etablissement_id=s["club"].etablissement_id)
    rattacher(en_base, collegue, s["club"])
    forum = ouvrir(s["nav_encadreur"])
    nav = connecter(client, "collegue")
    # Un collègue du club anime avec les mêmes droits.
    assert nav.get(f"{CLUB}/{forum['id']}").json()["droits"]["animer"] is True
    en_base(
        lambda db: db.execute(
            update(Rattachement).where(Rattachement.encadreur_id == collegue.id).values(etat=EtatRattachement.retire)
        )
    )
    assert nav.get(f"{CLUB}/{forum['id']}").status_code == 404
    assert nav.post(f"{MES}/{forum['id']}/clore").status_code == 404


def test_la_visibilite_ne_change_jamais(s: Any) -> None:
    forum = ouvrir(s["nav_encadreur"])
    corps = SUJET | {"version": forum["version"], "visibilite": "public"}
    assert s["nav_encadreur"].put(f"{MES}/{forum['id']}", json=corps).status_code == 422
    corps.pop("visibilite")
    modifie = s["nav_encadreur"].put(f"{MES}/{forum['id']}", json=corps | {"titre": "Un autre titre de forum"})
    assert modifie.status_code == 200
    assert (modifie.json()["visibilite"], modifie.json()["titre"]) == ("prive", "Un autre titre de forum")
    # La version lue protège des modifications simultanées.
    assert s["nav_encadreur"].put(f"{MES}/{forum['id']}", json=corps).status_code == 409


def test_un_forum_clos_se_lit_sans_nouveau_message(s: Any) -> None:
    forum = ouvrir(s["nav_encadreur"])
    dire(s["nav_membre"], CLUB, forum["id"])
    assert s["nav_encadreur"].post(f"{MES}/{forum['id']}/clore").json()["etat"] == "clos"
    assert s["nav_encadreur"].post(f"{MES}/{forum['id']}/clore").status_code == 409
    refus = ecrire(s["nav_membre"], CLUB, forum["id"], "Encore un mot")
    assert refus.status_code == 403
    assert "clos" in refus.json()["detail"]
    assert len(lire(s["nav_membre"], CLUB, forum["id"])) == 1
    s["nav_encadreur"].post(f"{MES}/{forum['id']}/rouvrir")
    dire(s["nav_membre"], CLUB, forum["id"], "Encore un mot")


@pytest.mark.parametrize("cause", ["suspendu", "sans_encadreur"])
def test_un_club_en_pause_met_ses_forums_en_lecture_seule(
    s: Any, en_base: Any, creer_encadreur: Any, cause: str, client: Any
) -> None:
    prive = ouvrir(s["nav_encadreur"])["id"]
    public = publier(s, en_base)
    if cause == "suspendu":
        en_base(lambda db: db.execute(update(Club).values(etat=EtatClub.suspendu)))
    else:
        en_base(lambda db: db.execute(update(Rattachement).values(etat=EtatRattachement.retire)))
    assert ecrire(s["nav_membre"], PUBLICS, public).status_code == 403
    assert client.get(f"{PUBLICS}/{public}").status_code == 200
    assert ecrire(s["nav_membre"], CLUB, prive).status_code == 403
    assert len(lire(s["nav_membre"], CLUB, prive)) == 0
    if cause == "suspendu":
        version = s["nav_encadreur"].get(f"{MES}/{prive}").json()["version"]
        assert s["nav_encadreur"].put(f"{MES}/{prive}", json=SUJET | {"version": version}).status_code == 403


def test_au_plus_dix_forums_prives_ouverts(s: Any) -> None:
    forums = [ouvrir(s["nav_encadreur"], titre=f"Forum numéro {i}") for i in range(10)]
    assert s["nav_encadreur"].post(MES, json=SUJET | {"visibilite": "prive"}).status_code == 409
    s["nav_encadreur"].post(f"{MES}/{forums[0]['id']}/clore")
    ouvrir(s["nav_encadreur"])
    assert s["nav_encadreur"].post(f"{MES}/{forums[0]['id']}/rouvrir").status_code == 409


def test_un_ancien_eleve_ne_lit_plus_rien_et_n_est_plus_prevenu(s: Any, en_base: Any) -> None:
    """Son adhésion reste active en base (spec 034) ; les forums privés de mineurs lui sont fermés."""
    forum = ouvrir(s["nav_encadreur"])
    message = dire(s["nav_membre"], CLUB, forum["id"])
    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.id == s["membre"].id).values(ancien_eleve_le=datetime.now(UTC))
        )
    )
    nav, avant = s["nav_membre"], len(avis(en_base, s["membre"].id))
    assert nav.get(f"{CLUB}/{forum['id']}").status_code == 404
    assert nav.get(f"{CLUB}/{forum['id']}/messages").status_code == 404
    assert nav.get(CLUB).status_code == 404
    assert ecrire(nav, CLUB, forum["id"]).status_code == 404
    ouvrir(s["nav_encadreur"], titre="Un second forum")
    dire(s["nav_president"], CLUB, forum["id"], "Bonne idée", reponse_a=message)
    assert retirer(s["nav_encadreur"], message).status_code == 204
    assert len(avis(en_base, s["membre"].id)) == avant


def test_un_eleve_restreint_lit_sans_ecrire_ni_signaler(s: Any, en_base: Any) -> None:
    forum = ouvrir(s["nav_encadreur"])["id"]
    message = dire(s["nav_president"], CLUB, forum)
    en_base(
        lambda db: db.execute(
            update(Eleve)
            .where(Eleve.utilisateur_id == s["membre"].id)
            .values(fiche_avant_le=datetime.now(UTC) - timedelta(days=1))
        )
    )
    detail = s["nav_membre"].get(f"{CLUB}/{forum}").json()
    assert (detail["droits"]["ecrire"], detail["droits"]["signaler"]) == (False, False)
    assert ecrire(s["nav_membre"], CLUB, forum).status_code == 403
    assert signaler(s["nav_membre"], CLUB, message).status_code == 403


def test_un_ex_membre_ne_recoit_rien_du_forum_prive(s: Any, en_base: Any) -> None:
    forum = ouvrir(s["nav_encadreur"])["id"]
    messages = [dire(s["nav_membre"], CLUB, forum, f"Message {i}") for i in range(2)]
    avant = len(avis(en_base, s["membre"].id))
    en_base(
        lambda db: db.execute(
            update(Adhesion).where(Adhesion.eleve_id == s["membre"].id).values(etat=EtatAdhesion.retiree)
        )
    )
    dire(s["nav_president"], CLUB, forum, "Je réponds", reponse_a=messages[0])
    signaler(s["nav_president"], CLUB, messages[1])
    s["nav_encadreur"].post(f"{MES}/messages/{messages[1]}/retablir")
    assert retirer(s["nav_encadreur"], messages[1]).status_code == 204
    assert exclure(s["nav_encadreur"], forum, messages[0]).status_code == 204
    [exclu] = s["nav_encadreur"].get(f"{MES}/{forum}/animation").json()["exclusions"]
    assert s["nav_encadreur"].delete(f"{MES}/{forum}/exclusions/{exclu['id']}").status_code == 204
    assert len(avis(en_base, s["membre"].id)) == avant


def test_un_encadreur_detache_perd_aussi_ses_forums_publics(s: Any, en_base: Any) -> None:
    publie = publier(s, en_base)
    attente = ouvrir(s["nav_encadreur"], "public", titre="En attente de l'équipe")
    s["nav_encadreur"].post(f"{MES}/{attente['id']}/soumettre", json={"version": attente["version"]})
    en_base(lambda db: db.execute(update(Rattachement).values(etat=EtatRattachement.retire)))
    for forum in (publie, attente["id"]):
        assert s["nav_encadreur"].get(f"{MES}/{forum}").status_code == 404
        assert s["nav_encadreur"].post(f"{MES}/{forum}/clore").status_code == 404
    assert s["nav_encadreur"].get(MES).status_code == 404
    refus = decider(s["admin"], contenu_du_forum(en_base, attente["id"]), "approuver")
    assert refus.status_code == 409


# Public -----------------------------------------------------------------------------------------------------------


def test_tout_le_monde_lit_un_forum_public(client: TestClient, s: Any, voisin: Any, en_base: Any) -> None:
    forum = publier(s, en_base)
    for nav in (client, s["nav_exterieur"], voisin["nav_membre"], s["admin"]):
        lu = nav.get(f"{PUBLICS}/{forum}")
        assert lu.status_code == 200
        assert lu.json()["titre"] == SUJET["titre"]
    assert client.get(f"{PUBLICS}/{forum}").json()["droits"]["ecrire"] is False
    assert [f["id"] for f in client.get(PUBLICS, params={"axe": SUJET["axe_code"]}).json()["forums"]] == [forum]
    assert client.get(PUBLICS, params={"axe": "autre"}).json()["total"] == 0


def test_qui_ecrit_dans_un_forum_public(client: TestClient, s: Any, voisin: Any, en_base: Any) -> None:
    forum = publier(s, en_base)
    # Élèves confirmés et encadreurs vérifiés, quel que soit leur club.
    for nav in (s["nav_membre"], s["nav_president"], voisin["nav_membre"], voisin["nav_encadreur"], s["nav_encadreur"]):
        assert ecrire(nav, PUBLICS, forum).status_code == 201
    assert ecrire(s["nav_exterieur"], PUBLICS, forum).status_code == 403
    assert ecrire(s["admin"], PUBLICS, forum).status_code == 403
    assert ecrire(Navigateur(client), PUBLICS, forum).status_code == 401


def test_un_brouillon_public_ne_se_lit_pas(client: TestClient, s: Any, creer_encadreur: Any, en_base: Any) -> None:
    collegue = creer_encadreur("collegue", etablissement_id=s["club"].etablissement_id)
    rattacher(en_base, collegue, s["club"])
    forum = ouvrir(s["nav_encadreur"], "public")
    assert client.get(f"{PUBLICS}/{forum['id']}").status_code == 404
    assert s["nav_encadreur"].get(f"{PUBLICS}/{forum['id']}").status_code == 404
    nav = connecter(client, "collegue")
    assert nav.get(f"{MES}/{forum['id']}").status_code == 404
    assert nav.get(MES).json()["forums"] == []
    assert nav.put(f"{MES}/{forum['id']}", json=SUJET | {"version": forum["version"]}).status_code == 404
    soumis = s["nav_encadreur"].post(f"{MES}/{forum['id']}/soumettre", json={"version": forum["version"]})
    assert soumis.json()["etat_contenu"] == "en_attente"
    assert nav.get(f"{MES}/{forum['id']}").json()["mien"] is False
    assert client.get(f"{PUBLICS}/{forum['id']}").status_code == 404
    assert contenu_du_forum(en_base, forum["id"]) not in client.get("/api/articles").text


@pytest.mark.parametrize("statut", [StatutCompte.suspendu])
def test_un_compte_suspendu_n_ecrit_plus(s: Any, en_base: Any, statut: StatutCompte) -> None:
    forum = publier(s, en_base)
    en_base(lambda db: db.execute(update(Utilisateur).where(Utilisateur.id == s["membre"].id).values(statut=statut)))
    assert ecrire(s["nav_membre"], PUBLICS, forum).status_code in (401, 403)


# Équipe -----------------------------------------------------------------------------------------------------------


def test_sans_le_droit_forums_l_equipe_ne_voit_rien(
    client: TestClient, s: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    forum = ouvrir(s["nav_encadreur"])["id"]
    message = dire(s["nav_membre"], CLUB, forum)
    lecteur = equipe(
        client, creer_collaborateur, "lecteur", droits={("tableau_de_bord", "consulter"), ("forums", "consulter")}
    )
    for nav in (s["admin"], s["nav_membre"], s["nav_encadreur"]):
        for route in ("", "/signalements", f"/{forum}", f"/{forum}/messages"):
            assert nav.get(f"{ADMIN}{route}").status_code in (401, 403), route
    assert lecteur.get(f"{ADMIN}/{forum}").status_code == 200
    motif = {"motif": "Pour voir"}
    for nav in (s["admin"], lecteur):
        assert nav.post(f"{ADMIN}/{forum}/clore", json=motif).status_code == 403
        assert nav.post(f"{ADMIN}/{forum}/rouvrir").status_code == 403
        assert nav.post(f"{ADMIN}/{forum}/retirer", json=motif).status_code == 403
        assert retirer_equipe(nav, message).status_code == 403
        assert nav.delete(f"{ADMIN}/{forum}/exclusions/{message}").status_code == 403
        assert nav.post(f"{ADMIN}/messages/{message}/classer").status_code == 403
        assert exclure(nav, forum, message, ADMIN).status_code == 403


def test_l_equipe_reste_dans_sa_dre(client: TestClient, s: Any, creer_collaborateur: Callable[..., Any]) -> None:
    forum = ouvrir(s["nav_encadreur"])["id"]
    message = dire(s["nav_membre"], CLUB, forum)
    signaler(s["nav_president"], CLUB, message)
    ailleurs = equipe(client, creer_collaborateur, "kara", perimetre_dre="kara")
    ici = equipe(client, creer_collaborateur, "golfe", perimetre_dre="grand-lome")
    assert ailleurs.get(ADMIN).json()["forums"] == []
    assert ailleurs.get(ADMIN).json()["signalements_en_attente"] == 0
    assert ailleurs.get(f"{ADMIN}/signalements").json() == []
    assert ailleurs.get(f"{ADMIN}/{forum}").status_code == 404
    assert ailleurs.get(f"{ADMIN}/{forum}/messages").status_code == 404
    assert retirer_equipe(ailleurs, message, "masque").status_code == 404
    assert exclure(ailleurs, forum, message, ADMIN).status_code == 404
    assert ailleurs.delete(f"{ADMIN}/{forum}/exclusions/{message}").status_code == 404
    assert ailleurs.post(f"{ADMIN}/messages/{message}/classer").status_code == 404
    assert ailleurs.post(f"{ADMIN}/{forum}/clore", json={"motif": "Pour voir"}).status_code == 404
    assert [f["id"] for f in ici.get(ADMIN).json()["forums"]] == [forum]
    assert ici.get(ADMIN).json()["signalements_en_attente"] == 1
