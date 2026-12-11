"""Contenus retirés du site (spec 074) : l'équipe les modifie, les republie ou les renvoie pour correction.

Rien de public sans la décision d'un modérateur habilité ; les points restent ceux de la première publication
(docs/RULES.md, ADR-0004)."""

from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.admin.models import JournalAudit
from app.comptes.models import StatutCompte, Utilisateur
from app.moderation.models import Contenu, EtatVersion, VersionContenu
from app.notifications.models import Notification
from app.points.models import MouvementPoints
from tests import commentaires
from tests.conftest import Navigateur, connecter_admin
from tests.photos import ARTICLES, FILE, MODERATION, PUBLICS, champs, connecter, creer_article, decider, soumettre
from tests.test_moderation_photos_equipe import envoyer_equipe, reussi

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def eleve(creer_eleve: Callable[..., Utilisateur]) -> Utilisateur:
    return creer_eleve()


@pytest.fixture
def auteur(client: TestClient, eleve: Utilisateur) -> Navigateur:
    navigateur = Navigateur(client)
    connecter(navigateur, "eleve1")
    return navigateur


def collaborateur(client: TestClient, creer_collaborateur: Callable[..., Any], identifiant: str, **options: Any) -> Any:
    creer_collaborateur(identifiant, double_auth=True, **options)
    navigateur = Navigateur(client)
    connecter_admin(navigateur, identifiant)  # type: ignore[arg-type]
    return navigateur


@pytest.fixture
def moderateur(client: TestClient, creer_collaborateur: Callable[..., Any]) -> Any:
    return collaborateur(client, creer_collaborateur, "moderateur", droits=MODERATION)


# Aides --------------------------------------------------------------------------------------------------------


def lire(nav: Any, contenu_id: str) -> dict[str, Any]:
    return reussi(nav.get(f"{FILE}/{contenu_id}"))


def retire(auteur: Any, moderateur: Any, **autres: Any) -> tuple[str, str]:
    """Un article publié puis retiré du site : (id, adresse)."""
    article = creer_article(auteur, **autres)
    soumettre(auteur, article["id"])
    adresse = str(decider(moderateur, article["id"], "approuver")["adresse"])
    decider(moderateur, article["id"], "depublier", "Une photo d'élève sans autorisation.")
    return article["id"], adresse


def agir(nav: Any, contenu_id: str, action: str, **corps: Any) -> Any:
    version = lire(nav, contenu_id)["version"]
    return nav.post(f"{FILE}/{contenu_id}/{action}", json={"version": version} | corps)


def modifier(nav: Any, contenu_id: str, **autres: Any) -> Any:
    version = lire(nav, contenu_id)["version"]
    return nav.put(f"{FILE}/{contenu_id}/brouillon", json=champs(**autres) | {"version": version})


def points(en_base: Callable[..., Any], utilisateur: Utilisateur) -> int:
    return int(
        en_base(
            lambda db: db.scalar(
                select(func.coalesce(func.sum(MouvementPoints.montant), 0)).where(
                    MouvementPoints.utilisateur_id == utilisateur.id
                )
            )
        )
    )


def notifications(en_base: Callable[..., Any], utilisateur: Utilisateur) -> list[str]:
    return list(
        en_base(
            lambda db: db.scalars(
                select(Notification.titre)
                .where(Notification.utilisateur_id == utilisateur.id)
                .order_by(Notification.cree_le, Notification.id)
            )
        )
    )


def journal(en_base: Callable[..., Any], contenu_id: str) -> list[str]:
    return list(
        en_base(
            lambda db: db.scalars(
                select(JournalAudit.action)
                .where(JournalAudit.cible_id == contenu_id)
                .order_by(JournalAudit.quand, JournalAudit.id)
            )
        )
    )


# Republier ------------------------------------------------------------------------------------------------------


def test_republier_remet_larticle_en_ligne_a_la_meme_adresse_sans_nouveaux_points(
    client: TestClient, auteur: Any, moderateur: Any, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    article_id, adresse = retire(auteur, moderateur)
    publie_le = en_base(lambda db: db.get(Contenu, UUID(article_id))).publie_le
    solde = points(en_base, eleve)
    assert client.get(f"{PUBLICS}/{adresse}").status_code == 404
    apercu = lire(moderateur, article_id)
    assert apercu["republication_possible"] and apercu["renvoi_possible"] and apercu["edition_possible"]

    apercu = reussi(agir(moderateur, article_id, "republier"))

    assert apercu["etat"] == "publie" and apercu["adresse"] == adresse
    assert client.get(f"{PUBLICS}/{adresse}").json()["titre"] == "Le lavage des mains au lycée"
    assert en_base(lambda db: db.get(Contenu, UUID(article_id))).publie_le == publie_le
    assert points(en_base, eleve) == solde
    assert notifications(en_base, eleve)[-1] == "Ton article « Le lavage des mains au lycée » est de nouveau en ligne"
    assert journal(en_base, article_id)[-1] == "article_republie"
    assert apercu["decisions"][0]["decision"] == "approuver" and apercu["decisions"][0]["republication"] is True
    assert apercu["decisions"][-1]["republication"] is False


@pytest.mark.parametrize("revision", ["en_attente", "refusee"])
def test_republier_rend_la_version_retiree_jamais_une_revision_refusee(
    client: TestClient, auteur: Any, moderateur: Any, revision: str
) -> None:
    """Une révision soumise après la publication tombe au retrait, ou a été refusée avant : elle ne part jamais en
    ligne, ni à la republication, ni dans le brouillon de l'équipe."""
    article = creer_article(auteur)
    soumettre(auteur, article["id"])
    adresse = str(decider(moderateur, article["id"], "approuver")["adresse"])
    version = auteur.get(f"{ARTICLES}/{article['id']}").json()["version"]
    reponse = auteur.patch(
        f"{ARTICLES}/{article['id']}", json=champs(titre="Une révision à ne pas publier") | {"version": version}
    )
    assert reponse.status_code == 200, reponse.text
    soumettre(auteur, article["id"])
    if revision == "refusee":
        decider(moderateur, article["id"], "refuser", "Cette révision n'est pas retenue.")
    decider(moderateur, article["id"], "depublier", "Une photo d'élève sans autorisation.")

    apercu = lire(moderateur, article["id"])
    assert apercu["titre"] == apercu["soumise"]["titre"] == "Le lavage des mains au lycée"
    assert apercu["republication_possible"]
    reussi(agir(moderateur, article["id"], "republier"))

    assert client.get(f"{PUBLICS}/{adresse}").json()["titre"] == "Le lavage des mains au lycée"


def test_un_contenu_qui_nest_plus_retire_ne_se_republie_pas(auteur: Any, moderateur: Any) -> None:
    article_id, _ = retire(auteur, moderateur)
    version = lire(moderateur, article_id)["version"]
    reussi(moderateur.post(f"{FILE}/{article_id}/republier", json={"version": version}))

    deuxieme = agir(moderateur, article_id, "republier")
    assert deuxieme.status_code == 409
    perime = moderateur.post(f"{FILE}/{article_id}/republier", json={"version": version})
    assert perime.status_code == 409


def test_republier_est_refuse_si_le_compte_de_lauteur_est_suspendu(
    auteur: Any, moderateur: Any, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    article_id, _ = retire(auteur, moderateur)

    async def suspendre(db: Any) -> None:
        utilisateur = await db.get(Utilisateur, eleve.id)
        utilisateur.statut = StatutCompte.suspendu
        await db.commit()

    en_base(suspendre)
    reponse = agir(moderateur, article_id, "republier")
    assert reponse.status_code == 409
    assert lire(moderateur, article_id)["etat"] == "depublie"


# Brouillon de l'équipe ------------------------------------------------------------------------------------------


def test_le_brouillon_de_lequipe_reste_hors_ligne_puis_part_a_la_republication(
    client: TestClient, auteur: Any, moderateur: Any, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    article_id, adresse = retire(auteur, moderateur)
    avant = notifications(en_base, eleve)

    apercu = reussi(modifier(moderateur, article_id, titre="Se laver les mains au lycée"))

    assert apercu["etat"] == "depublie" and apercu["brouillon_equipe"] is True
    assert apercu["soumise"]["titre"] == "Se laver les mains au lycée"
    assert apercu["titre"] == "Se laver les mains au lycée"
    assert client.get(f"{PUBLICS}/{adresse}").status_code == 404
    assert notifications(en_base, eleve) == avant
    # L'auteur ne voit que sa propre version.
    vue = auteur.get(f"{ARTICLES}/{article_id}").json()
    assert vue["champs"]["titre"] == "Le lavage des mains au lycée" and vue["etat"] == "depublie"
    # Un second enregistrement change le même brouillon ; la date que voit l'auteur ne bouge pas.
    modifie_le = en_base(lambda db: db.get(Contenu, UUID(article_id))).modifie_le
    reussi(modifier(moderateur, article_id, titre="Se laver les mains, chaque jour"))
    assert en_base(lambda db: db.get(Contenu, UUID(article_id))).modifie_le == modifie_le
    assert en_base(lambda db: db.scalar(select(func.count()).where(VersionContenu.par_equipe))) == 1

    reussi(agir(moderateur, article_id, "republier"))

    assert client.get(f"{PUBLICS}/{adresse}").json()["titre"] == "Se laver les mains, chaque jour"
    assert notifications(en_base, eleve)[-1] == (
        "Ton article « Se laver les mains, chaque jour » est de nouveau en ligne, avec des modifications de l'équipe"
    )
    assert "article_modifie_par_equipe" in journal(en_base, article_id)


def test_le_brouillon_refuse_des_champs_invalides(auteur: Any, moderateur: Any) -> None:
    article_id, _ = retire(auteur, moderateur)
    assert modifier(moderateur, article_id, titre="X").status_code == 422
    assert modifier(moderateur, article_id, axe_code="inconnu").status_code == 422
    assert lire(moderateur, article_id)["brouillon_equipe"] is False


def test_abandonner_le_brouillon_rend_la_version_retiree(
    client: TestClient, auteur: Any, moderateur: Any, en_base: Callable[..., Any]
) -> None:
    article_id, adresse = retire(auteur, moderateur)
    reussi(modifier(moderateur, article_id, titre="Un titre de l'équipe"))
    version = lire(moderateur, article_id)["version"]

    apercu = reussi(moderateur.delete(f"{FILE}/{article_id}/brouillon", params={"version": version}))

    assert apercu["brouillon_equipe"] is False
    assert apercu["titre"] == apercu["soumise"]["titre"] == "Le lavage des mains au lycée"
    assert moderateur.delete(f"{FILE}/{article_id}/brouillon", params={"version": apercu["version"]}).status_code == 409
    reussi(agir(moderateur, article_id, "republier"))
    assert client.get(f"{PUBLICS}/{adresse}").json()["titre"] == "Le lavage des mains au lycée"
    assert "article_brouillon_abandonne" in journal(en_base, article_id)


def test_une_photo_de_lequipe_sur_un_article_retire_attend_la_republication(
    client: TestClient, auteur: Any, moderateur: Any, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    article_id, adresse = retire(auteur, moderateur)
    avant = notifications(en_base, eleve)
    assert lire(moderateur, article_id)["photos_modifiables"] is True

    apercu = reussi(envoyer_equipe(moderateur, article_id, legende="Photo de l'équipe"))

    assert apercu["brouillon_equipe"] is True
    photo = apercu["photos_soumises"][0]["id"]
    assert moderateur.get(f"{FILE}/{article_id}/photos/{photo}/vignette").status_code == 200
    assert notifications(en_base, eleve) == avant
    assert auteur.get(f"{ARTICLES}/{article_id}").json()["photos"] == []

    reussi(agir(moderateur, article_id, "republier"))
    article = client.get(f"{PUBLICS}/{adresse}").json()
    assert article["couverture"]["id"] == photo
    assert client.get(f"{PUBLICS}/{adresse}/photos/{photo}/grande").status_code == 200


def test_lauteur_qui_reprend_son_article_abandonne_le_brouillon_de_lequipe(
    auteur: Any, moderateur: Any, en_base: Callable[..., Any]
) -> None:
    article_id, _ = retire(auteur, moderateur)
    reussi(modifier(moderateur, article_id, titre="Un titre de l'équipe"))
    version = auteur.get(f"{ARTICLES}/{article_id}").json()["version"]

    reponse = auteur.patch(
        f"{ARTICLES}/{article_id}", json=champs(chapo="Un chapô réécrit par l'élève lui-même.") | {"version": version}
    )

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["champs"]["titre"] == "Le lavage des mains au lycée"
    etats = en_base(lambda db: db.scalars(select(VersionContenu.etat).where(VersionContenu.par_equipe)))
    assert list(etats) == [EtatVersion.retiree]
    apercu = lire(moderateur, article_id)
    assert apercu["etat"] == "brouillon" and not apercu["republication_possible"]
    assert agir(moderateur, article_id, "republier").status_code == 409
    assert journal(en_base, article_id).count("article_brouillon_abandonne") == 1


def test_deux_moderateurs_sur_le_meme_brouillon(
    client: TestClient, auteur: Any, moderateur: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    article_id, _ = retire(auteur, moderateur)
    collegue = collaborateur(client, creer_collaborateur, "collegue", droits=MODERATION)
    version = lire(moderateur, article_id)["version"]
    reussi(
        moderateur.put(
            f"{FILE}/{article_id}/brouillon", json=champs(titre="Le titre de la première") | {"version": version}
        )
    )

    perime = collegue.put(
        f"{FILE}/{article_id}/brouillon", json=champs(titre="Le titre de la seconde") | {"version": version}
    )

    assert perime.status_code == 409
    assert lire(moderateur, article_id)["titre"] == "Le titre de la première"


# Renvoyer pour correction ----------------------------------------------------------------------------------------


def test_renvoyer_pour_correction_rend_larticle_a_son_auteur(
    auteur: Any, moderateur: Any, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    article_id, _ = retire(auteur, moderateur)

    apercu = reussi(agir(moderateur, article_id, "renvoyer", motif="Retire la photo, puis renvoie-le."))

    assert apercu["etat"] == "a_corriger" and apercu["en_ligne"] is False
    assert notifications(en_base, eleve)[-1] == "« Le lavage des mains au lycée » est à corriger"
    vue = auteur.get(f"{ARTICLES}/{article_id}").json()
    assert vue["etat"] == "a_corriger" and vue["derniere_decision"]["motif"] == "Retire la photo, puis renvoie-le."
    corrige = auteur.patch(
        f"{ARTICLES}/{article_id}", json=champs(titre="Le lavage des mains, corrigé") | {"version": vue["version"]}
    )
    assert corrige.status_code == 200, corrige.text
    soumettre(auteur, article_id)
    assert lire(moderateur, article_id)["etat"] == "en_attente"
    assert lire(moderateur, article_id)["titre"] == "Le lavage des mains, corrigé"
    # Approuvée après correction : une approbation ordinaire, pas une republication.
    decisions = decider(moderateur, article_id, "approuver")["decisions"]
    assert decisions[0]["decision"] == "approuver" and decisions[0]["republication"] is False


def test_renvoyer_avec_un_brouillon_donne_le_texte_de_lequipe_a_lauteur(auteur: Any, moderateur: Any) -> None:
    article_id, _ = retire(auteur, moderateur)
    reussi(modifier(moderateur, article_id, titre="Un titre proposé par l'équipe"))

    reussi(agir(moderateur, article_id, "renvoyer", motif="Relis notre proposition de titre."))

    assert auteur.get(f"{ARTICLES}/{article_id}").json()["champs"]["titre"] == "Un titre proposé par l'équipe"


def test_renvoyer_exige_un_motif(auteur: Any, moderateur: Any) -> None:
    article_id, _ = retire(auteur, moderateur)
    assert agir(moderateur, article_id, "renvoyer", motif="   ").status_code == 422
    assert agir(moderateur, article_id, "renvoyer").status_code == 422


def test_retire_pendant_que_lauteur_le_retravaillait(auteur: Any, moderateur: Any) -> None:
    article = creer_article(auteur)
    soumettre(auteur, article["id"])
    decider(moderateur, article["id"], "approuver")
    version = auteur.get(f"{ARTICLES}/{article['id']}").json()["version"]
    reponse = auteur.patch(
        f"{ARTICLES}/{article['id']}", json=champs(titre="Ma nouvelle version") | {"version": version}
    )
    assert reponse.status_code == 200, reponse.text
    decider(moderateur, article["id"], "depublier", "Une photo d'élève sans autorisation.")

    apercu = lire(moderateur, article["id"])
    assert apercu["etat"] == "depublie"
    assert not apercu["republication_possible"] and not apercu["edition_possible"] and apercu["renvoi_possible"]
    assert agir(moderateur, article["id"], "republier").status_code == 409
    assert modifier(moderateur, article["id"]).status_code == 409

    reussi(agir(moderateur, article["id"], "renvoyer", motif="Reprends ta nouvelle version."))
    assert auteur.get(f"{ARTICLES}/{article['id']}").json()["champs"]["titre"] == "Ma nouvelle version"


# Autres types ----------------------------------------------------------------------------------------------------


def test_un_commentaire_retire_se_republie_mais_ne_se_corrige_pas(
    client: TestClient, creer_eleve: Callable[..., Utilisateur], creer_collaborateur: Callable[..., Any]
) -> None:
    creer_eleve()
    moderateur = commentaires.moderateur(client, creer_collaborateur)
    auteur = commentaires.connecter(client, "eleve1")
    adresse = commentaires.publier_article(auteur, moderateur)
    commentaire = commentaires.envoyer(auteur, adresse)
    retrait = commentaires.decider(moderateur, commentaire["id"], "depublier", "Hors sujet.")
    assert retrait.status_code == 200, retrait.text

    apercu = lire(moderateur, commentaire["id"])
    assert apercu["republication_possible"] and not apercu["renvoi_possible"] and not apercu["edition_possible"]
    assert agir(moderateur, commentaire["id"], "renvoyer", motif="Reformule.").status_code == 409
    assert modifier(moderateur, commentaire["id"]).status_code == 409

    reussi(agir(moderateur, commentaire["id"], "republier"))
    textes = [c["texte"] for c in commentaires.publics(client, adresse).json()["commentaires"]]
    assert textes == ["Bravo au club, on fait pareil chez nous !"]


def test_un_article_de_lequipe_retire_se_republie_sans_avis_ni_par_son_createur(
    client: TestClient, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    """Spec 061 : l'article appartient à l'équipe ; son créateur ne décide jamais de son propre contenu."""
    droits = MODERATION | {("contenus", a) for a in ("consulter", "creer", "modifier", "approuver", "depublier")}
    redactrice = collaborateur(client, creer_collaborateur, "redactrice", droits=droits)
    cheffe = collaborateur(client, creer_collaborateur, "cheffe", droits=droits)
    article = redactrice.post("/api/admin/articles", json=champs()).json()
    publie = redactrice.post(f"/api/admin/articles/{article['id']}/publier", json={"version": article["version"]})
    assert publie.status_code == 200, publie.text
    decider(cheffe, article["id"], "depublier", "Retiré le temps de vérifier les chiffres.")
    avant = en_base(lambda db: db.scalar(select(func.count()).select_from(Notification)))

    assert agir(redactrice, article["id"], "republier").status_code == 403
    reussi(agir(cheffe, article["id"], "republier"))

    assert en_base(lambda db: db.scalar(select(func.count()).select_from(Notification))) == avant


# Droits -----------------------------------------------------------------------------------------------------------


def test_sans_le_droit_dapprouver_les_actions_sont_refusees(
    client: TestClient, auteur: Any, moderateur: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    article_id, _ = retire(auteur, moderateur)
    lecteur = collaborateur(client, creer_collaborateur, "lecteur", droits={("moderation", "consulter")})

    apercu = lire(lecteur, article_id)
    assert not apercu["republication_possible"] and not apercu["renvoi_possible"] and not apercu["edition_possible"]
    assert agir(lecteur, article_id, "republier").status_code == 403
    assert agir(lecteur, article_id, "renvoyer", motif="Corrige.").status_code == 403
    assert modifier(lecteur, article_id).status_code == 403
    assert lire(moderateur, article_id)["etat"] == "depublie"


def test_hors_de_sa_dre_le_contenu_est_introuvable(
    client: TestClient, auteur: Any, moderateur: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    article_id, _ = retire(auteur, moderateur)
    kara = collaborateur(client, creer_collaborateur, "moderateur.kara", droits=MODERATION, perimetre_dre="kara")
    version = lire(moderateur, article_id)["version"]

    assert kara.post(f"{FILE}/{article_id}/republier", json={"version": version}).status_code == 404
    assert kara.put(f"{FILE}/{article_id}/brouillon", json=champs() | {"version": version}).status_code == 404


def test_un_contenu_inconnu_est_introuvable(moderateur: Any) -> None:
    inconnu = "0190a0c0-0000-7000-8000-000000000000"
    assert moderateur.post(f"{FILE}/{inconnu}/republier", json={"version": 1}).status_code == 404
