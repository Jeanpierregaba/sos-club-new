"""Photos des articles gérées par l'équipe (spec 067, ADR-0019).

Écrits avant le code : droits dans l'API pour la ressource, et rien de publié sans un modérateur habilité
(docs/RULES.md, docs/TESTING.md)."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.admin.models import JournalAudit
from app.comptes.models import StatutCompte, Utilisateur
from app.moderation.models import Contenu, EtatVersion, Photo, VersionContenu
from app.notifications.models import Notification
from app.points.models import MouvementPoints
from tests.conftest import Navigateur, connecter_admin
from tests.photos import (
    ARTICLES,
    FILE,
    MODERATION,
    PUBLICS,
    ajouter,
    champs,
    connecter,
    creer_article,
    decider,
    image,
    soumettre,
)

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def auteur(client: TestClient, creer_eleve: Callable[..., Utilisateur]) -> Navigateur:
    creer_eleve()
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


def version_de(nav: Any, contenu_id: str) -> int:
    return int(nav.get(f"{FILE}/{contenu_id}").json()["version"])


def envoyer_equipe(
    nav: Any,
    contenu_id: str,
    *,
    remplace: str | None = None,
    version: int | None = None,
    attestation: bool = True,
    legende: str | None = None,
    couverture: bool = False,
) -> Any:
    donnees: dict[str, str] = {"version": str(version if version is not None else version_de(nav, contenu_id))}
    if attestation:
        donnees["attestation"] = "true"
    if legende is not None:
        donnees["legende"] = legende
    if remplace is None:
        donnees["couverture"] = "true" if couverture else "false"
    chemin = f"{FILE}/{contenu_id}/photos" + (f"/{remplace}/remplacer" if remplace else "")
    return nav.post(chemin, data=donnees, files={"fichier": ("photo.jpg", image(), "image/jpeg")})


def reussi(reponse: Any) -> dict[str, Any]:
    assert reponse.status_code == 200, reponse.text
    return dict(reponse.json())


def ids(photos: list[dict[str, Any]]) -> list[str]:
    return [str(p["id"]) for p in photos]


def fichiers(dossier: Path) -> list[str]:
    return sorted(p.name for p in (dossier / "photos").glob("*")) if (dossier / "photos").exists() else []


def etat_en_base(en_base: Callable[..., Any], article_id: str) -> tuple[Any, ...]:
    """Ce qui doit rester tel quel après un refus : version, versions, photos et notifications."""
    return (
        en_base(lambda db: db.scalar(select(Contenu.version).where(Contenu.id == article_id))),
        en_base(lambda db: db.scalar(select(func.count()).select_from(VersionContenu))),
        en_base(lambda db: db.scalar(select(func.count()).select_from(Photo))),
        en_base(lambda db: db.scalar(select(func.count()).select_from(Notification))),
    )


def publier(auteur: Any, moderateur: Any, *, legende: str = "Les élèves au point d'eau") -> tuple[str, str, str]:
    """Un article publié avec une photo de couverture : (id, photo, adresse)."""
    article = creer_article(auteur)
    photo = str(ajouter(auteur, article["id"], couverture=True, legende=legende)["photos"][0]["id"])
    soumettre(auteur, article["id"])
    adresse = str(decider(moderateur, article["id"], "approuver")["adresse"])
    return article["id"], photo, adresse


def photos_publiques(client: TestClient, adresse: str) -> list[str]:
    """La couverture puis la galerie, comme sur la page de l'article."""
    article = client.get(f"{PUBLICS}/{adresse}").json()
    return ([str(article["couverture"]["id"])] if article["couverture"] else []) + ids(article["photos"])


# Article en attente --------------------------------------------------------------------------------------------


def test_une_photo_ajoutee_pendant_la_relecture_est_publiee_avec_larticle(
    client: TestClient, auteur: Any, moderateur: Any
) -> None:
    article = creer_article(auteur)
    soumettre(auteur, article["id"])

    apercu = reussi(envoyer_equipe(moderateur, article["id"], legende="Photo de l'équipe"))

    assert len(apercu["photos_soumises"]) == 1
    photo = apercu["photos_soumises"][0]
    assert photo["couverture"] is True and photo["legende"] == "Photo de l'équipe"
    assert apercu["etat"] == "en_attente"
    adresse = decider(moderateur, article["id"], "approuver")["adresse"]
    assert photos_publiques(client, adresse) == [photo["id"]]
    assert client.get(f"{PUBLICS}/{adresse}/photos/{photo['id']}/grande").status_code == 200


def test_lapercu_dit_si_les_photos_sont_modifiables(
    client: TestClient, auteur: Any, moderateur: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    lecteur = collaborateur(client, creer_collaborateur, "lecteur", droits={("moderation", "consulter")})
    article = creer_article(auteur)
    soumettre(auteur, article["id"])

    assert moderateur.get(f"{FILE}/{article['id']}").json()["photos_modifiables"] is True
    assert lecteur.get(f"{FILE}/{article['id']}").json()["photos_modifiables"] is False

    decider(moderateur, article["id"], "approuver")
    assert moderateur.get(f"{FILE}/{article['id']}").json()["photos_modifiables"] is True

    # L'auteur retravaille son article : plus rien à modifier pour l'équipe.
    version = auteur.get(f"{ARTICLES}/{article['id']}").json()["version"]
    assert auteur.patch(f"{ARTICLES}/{article['id']}", json=champs(version=version)).status_code == 200
    assert moderateur.get(f"{FILE}/{article['id']}").json()["photos_modifiables"] is False


# Article en ligne ----------------------------------------------------------------------------------------------


def test_une_photo_ajoutee_a_un_article_en_ligne_parait_aussitot_sans_rien_changer_dautre(
    client: TestClient, auteur: Any, moderateur: Any, en_base: Callable[..., Any]
) -> None:
    article_id, ancienne, adresse = publier(auteur, moderateur)

    async def etat(db: Any) -> tuple[Any, ...]:
        c = await db.get(Contenu, article_id)
        return (c.adresse, c.publie_le, c.etat.value, c.version_travail_id, c.version_publiee_id)

    avant = en_base(etat)
    points_avant = en_base(lambda db: db.scalar(select(func.count()).select_from(MouvementPoints)))

    apercu = reussi(envoyer_equipe(moderateur, article_id))

    nouvelle = next(p for p in ids(apercu["photos_publiees"]) if p != ancienne)
    assert photos_publiques(client, adresse) == [ancienne, nouvelle]
    assert client.get(f"{PUBLICS}/{adresse}/photos/{nouvelle}/grande").status_code == 200
    apres = en_base(etat)
    assert apres[:3] == (avant[0], avant[1], "publie")
    assert apres[3] is None and apres[4] != avant[4]
    assert en_base(lambda db: db.scalar(select(func.count()).select_from(MouvementPoints))) == points_avant
    versions = en_base(
        lambda db: db.scalars(
            select(VersionContenu.etat).where(VersionContenu.contenu_id == article_id).order_by(VersionContenu.numero)
        )
    )
    assert list(versions) == [EtatVersion.approuvee, EtatVersion.approuvee]


def test_remplacer_garde_le_rang_la_couverture_et_la_legende(client: TestClient, auteur: Any, moderateur: Any) -> None:
    article_id, ancienne, adresse = publier(auteur, moderateur, legende="Le point d'eau")

    apercu = reussi(envoyer_equipe(moderateur, article_id, remplace=ancienne))

    (photo,) = apercu["photos_publiees"]
    assert photo["id"] != ancienne
    assert photo["couverture"] is True and photo["legende"] == "Le point d'eau"
    assert photos_publiques(client, adresse) == [photo["id"]]
    assert client.get(f"{PUBLICS}/{adresse}/photos/{ancienne}/grande").status_code == 404


def test_remplacer_avec_une_nouvelle_legende(client: TestClient, auteur: Any, moderateur: Any) -> None:
    article = creer_article(auteur)
    premiere = str(ajouter(auteur, article["id"])["photos"][0]["id"])
    ajouter(auteur, article["id"])
    soumettre(auteur, article["id"])

    apercu = reussi(envoyer_equipe(moderateur, article["id"], remplace=premiere, legende="Plus nette"))

    photos = apercu["photos_soumises"]
    assert premiere not in ids(photos)
    assert [(p["couverture"], p["legende"]) for p in photos] == [
        (True, "Plus nette"),
        (False, "Les élèves au point d'eau"),
    ]


def test_retirer_une_photo_dun_article_en_ligne(client: TestClient, auteur: Any, moderateur: Any) -> None:
    article_id, photo, adresse = publier(auteur, moderateur)

    reponse = moderateur.delete(
        f"{FILE}/{article_id}/photos/{photo}", params={"version": version_de(moderateur, article_id)}
    )

    assert reussi(reponse)["photos_publiees"] == []
    assert photos_publiques(client, adresse) == []
    assert client.get(f"{PUBLICS}/{adresse}/photos/{photo}/grande").status_code == 404


def test_changer_la_legende_et_la_couverture(client: TestClient, auteur: Any, moderateur: Any) -> None:
    article_id, premiere, adresse = publier(auteur, moderateur)
    seconde = next(p for p in ids(reussi(envoyer_equipe(moderateur, article_id))["photos_publiees"]) if p != premiere)

    reponse = moderateur.patch(
        f"{FILE}/{article_id}/photos/{seconde}",
        json={"version": version_de(moderateur, article_id), "legende": "La cour", "couverture": True},
    )

    photos = reussi(reponse)["photos_publiees"]
    assert (photos[0]["id"], photos[0]["couverture"], photos[0]["legende"]) == (seconde, True, "La cour")
    assert photos_publiques(client, adresse) == [seconde, premiere]


# Autres auteurs ------------------------------------------------------------------------------------------------


def test_larticle_dun_encadrant(client: TestClient, moderateur: Any, creer_encadreur: Callable[..., Any]) -> None:
    creer_encadreur()
    encadrant = Navigateur(client)
    connecter(encadrant, "encadreur1")
    article_id, photo, adresse = publier(encadrant, moderateur)

    apercu = reussi(envoyer_equipe(moderateur, article_id, remplace=photo))

    assert photos_publiques(client, adresse) == ids(apercu["photos_publiees"])


def test_une_actualite_de_club(
    client: TestClient,
    creer_eleve: Callable[..., Any],
    creer_club: Callable[..., Any],
    creer_encadreur: Callable[..., Any],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    from tests.espace_club import ACTUALITES, champs_actualite, scene

    club = scene(client, creer_eleve, creer_club, creer_encadreur, creer_collaborateur, en_base)
    corps = club["nav_president"].post(ACTUALITES, json=champs_actualite()).json()
    soumis = club["nav_president"].post(f"{ACTUALITES}/{corps['id']}/soumettre", json={"version": corps["version"]})
    assert soumis.status_code == 200, soumis.text

    photo = reussi(envoyer_equipe(club["admin"], corps["id"]))["photos_soumises"][0]["id"]
    adresse = decider(club["admin"], corps["id"], "approuver")["adresse"]

    assert photos_publiques(client, adresse) == [photo]
    notes = en_base(
        lambda db: db.scalars(select(Notification.lien).where(Notification.type == "actualite_photos_equipe"))
    )
    assert list(notes) == ["/mon-club"]


# Refus ---------------------------------------------------------------------------------------------------------


def test_sans_le_droit_dapprouver_refus(
    client: TestClient, auteur: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    lecteur = collaborateur(client, creer_collaborateur, "lecteur", droits={("moderation", "consulter")})
    article = creer_article(auteur)
    soumettre(auteur, article["id"])

    assert envoyer_equipe(lecteur, article["id"]).status_code == 403


def test_hors_de_sa_dre_larticle_nexiste_pas(
    client: TestClient, auteur: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    kara = collaborateur(client, creer_collaborateur, "kara", droits=MODERATION, perimetre_dre="kara")
    article = creer_article(auteur)
    soumettre(auteur, article["id"])

    assert envoyer_equipe(kara, article["id"], version=1).status_code == 404


def test_une_version_perimee_est_refusee(auteur: Any, moderateur: Any) -> None:
    article = creer_article(auteur)
    soumettre(auteur, article["id"])
    version = version_de(moderateur, article["id"])
    reussi(envoyer_equipe(moderateur, article["id"], version=version))

    reponse = envoyer_equipe(moderateur, article["id"], version=version)

    assert reponse.status_code == 409
    assert "changé" in reponse.json()["detail"]


def test_pendant_que_lauteur_retravaille_refus(auteur: Any, moderateur: Any) -> None:
    article_id, _, _ = publier(auteur, moderateur)
    version = auteur.get(f"{ARTICLES}/{article_id}").json()["version"]
    assert auteur.patch(f"{ARTICLES}/{article_id}", json=champs(version=version)).status_code == 200

    reponse = envoyer_equipe(moderateur, article_id)

    assert reponse.status_code == 409
    assert "en train de modifier" in reponse.json()["detail"]


def test_un_article_a_corriger_est_refuse(auteur: Any, moderateur: Any) -> None:
    article = creer_article(auteur)
    soumettre(auteur, article["id"])
    decider(moderateur, article["id"], "corriger", "Ajoute une source à ton texte, s'il te plaît.")

    reponse = envoyer_equipe(moderateur, article["id"])

    assert reponse.status_code == 409
    assert "en train de modifier" in reponse.json()["detail"]


def test_un_article_refuse_ne_change_plus(auteur: Any, moderateur: Any) -> None:
    article_id = creer_article(auteur)["id"]
    soumettre(auteur, article_id)
    decider(moderateur, article_id, "refuser", "Ce contenu ne respecte pas la charte du site.")

    reponse = envoyer_equipe(moderateur, article_id)

    assert reponse.status_code == 409
    assert "ne peuvent plus" in reponse.json()["detail"]


def test_un_article_retire_change_dans_le_brouillon_de_lequipe(
    client: TestClient, auteur: Any, moderateur: Any
) -> None:
    """Spec 074 : sur un article retiré, la photo va dans le brouillon de l'équipe, qui reste hors ligne."""
    article_id, _, adresse = publier(auteur, moderateur)
    decider(moderateur, article_id, "depublier", "Ce contenu ne respecte pas la charte du site.")

    apercu = reussi(envoyer_equipe(moderateur, article_id))

    assert apercu["etat"] == "depublie" and apercu["brouillon_equipe"] is True
    assert client.get(f"{PUBLICS}/{adresse}").status_code == 404


def test_sans_attestation_refus(auteur: Any, moderateur: Any) -> None:
    article_id, photo, _ = publier(auteur, moderateur)

    for reponse in (
        envoyer_equipe(moderateur, article_id, attestation=False),
        envoyer_equipe(moderateur, article_id, remplace=photo, attestation=False),
    ):
        assert reponse.status_code == 422
        assert "attestation" in reponse.json()["detail"]


def test_cinq_photos_au_plus_mais_un_remplacement_reste_possible(auteur: Any, moderateur: Any) -> None:
    article = creer_article(auteur)
    for _ in range(5):
        ajouter(auteur, article["id"])
    soumettre(auteur, article["id"])
    premiere = moderateur.get(f"{FILE}/{article['id']}").json()["photos_soumises"][0]["id"]

    assert envoyer_equipe(moderateur, article["id"]).status_code == 409
    assert len(reussi(envoyer_equipe(moderateur, article["id"], remplace=premiere))["photos_soumises"]) == 5


def test_une_photo_inconnue_ou_dun_autre_article(auteur: Any, moderateur: Any) -> None:
    article_id, _, _ = publier(auteur, moderateur)
    autre_id, autre_photo, _ = publier(auteur, moderateur)

    assert envoyer_equipe(moderateur, article_id, remplace=autre_photo).status_code == 404
    reponse = moderateur.delete(
        f"{FILE}/{article_id}/photos/{autre_photo}", params={"version": version_de(moderateur, article_id)}
    )
    assert reponse.status_code == 404
    assert autre_photo in ids(moderateur.get(f"{FILE}/{autre_id}").json()["photos_publiees"])


def test_un_contenu_qui_nest_pas_un_article(
    client: TestClient, auteur: Any, moderateur: Any, creer_eleve: Callable[..., Any]
) -> None:
    from tests.commentaires import envoyer as commenter

    _, _, adresse = publier(auteur, moderateur)
    commentaire = commenter(auteur, adresse)

    assert envoyer_equipe(moderateur, str(commentaire["id"]), version=1).status_code == 404


def test_lauteur_suspendu_nempeche_pas_de_retirer_une_photo(
    auteur: Any, moderateur: Any, en_base: Callable[..., Any]
) -> None:
    article_id, photo, _ = publier(auteur, moderateur)

    async def suspendre(db: Any) -> None:
        compte = await db.scalar(select(Utilisateur).where(Utilisateur.identifiant == "eleve1"))
        compte.statut = StatutCompte.suspendu
        await db.commit()

    en_base(suspendre)

    reponse = moderateur.delete(
        f"{FILE}/{article_id}/photos/{photo}", params={"version": version_de(moderateur, article_id)}
    )
    assert reponse.status_code == 200, reponse.text


# Auteur prévenu, journal ---------------------------------------------------------------------------------------


def test_lauteur_est_prevenu_une_fois_tant_quil_na_pas_lu(auteur: Any, moderateur: Any) -> None:
    article_id, photo, _ = publier(auteur, moderateur)

    def notes() -> list[dict[str, Any]]:
        return [n for n in auteur.get("/api/notifications").json()["notifications"] if "photos" in n["titre"]]

    reussi(envoyer_equipe(moderateur, article_id))
    reussi(envoyer_equipe(moderateur, article_id, remplace=photo))

    (note,) = notes()
    assert (
        note["titre"]
        == "L'équipe des Clubs Santé a modifié les photos de ton article « Le lavage des mains au lycée »."
    )
    assert note["lien"] == f"/mes-articles/{article_id}"

    assert auteur.post(f"/api/notifications/{note['id']}/lue").status_code == 204
    premiere = next(iter(moderateur.get(f"{FILE}/{article_id}").json()["photos_publiees"]))["id"]
    moderateur.delete(f"{FILE}/{article_id}/photos/{premiere}", params={"version": version_de(moderateur, article_id)})

    assert len(notes()) == 2


def test_chaque_action_est_journalisee(auteur: Any, moderateur: Any, en_base: Callable[..., Any]) -> None:
    article_id, photo, _ = publier(auteur, moderateur)

    nouvelle = next(p for p in ids(reussi(envoyer_equipe(moderateur, article_id))["photos_publiees"]) if p != photo)
    remplacante = next(
        p
        for p in ids(reussi(envoyer_equipe(moderateur, article_id, remplace=nouvelle))["photos_publiees"])
        if p not in {photo, nouvelle}
    )
    moderateur.delete(f"{FILE}/{article_id}/photos/{photo}", params={"version": version_de(moderateur, article_id)})

    lignes = en_base(
        lambda db: db.execute(
            select(JournalAudit.action, JournalAudit.auteur_libelle, JournalAudit.details)
            .where(JournalAudit.cible_id == article_id, JournalAudit.action.like("photo_%"))
            .order_by(JournalAudit.quand)
        )
    )
    actions = [(action, details) for action, _, details in lignes]
    assert [a for a, _ in actions][-3:] == ["photo_ajoutee", "photo_remplacee", "photo_retiree"]
    equipe = [d for _, d in actions if d.get("par_equipe")]
    assert [d["photo_id"] for d in equipe] == [nouvelle, remplacante, photo]
    assert equipe[1]["remplace"] == nouvelle


def test_lauteur_voit_et_lit_une_photo_de_lequipe(auteur: Any, moderateur: Any) -> None:
    article_id, _, _ = publier(auteur, moderateur)
    photos = reussi(envoyer_equipe(moderateur, article_id))["photos_publiees"]

    vue = auteur.get(f"{ARTICLES}/{article_id}").json()

    assert ids(vue["photos"]) == ids(photos)
    for photo in ids(photos):
        for taille in ("grande", "vignette"):
            assert auteur.get(f"{ARTICLES}/{article_id}/photos/{photo}/{taille}").status_code == 200


# Relecture : journal des changements, garde-fous et pannes -------------------------------------------------------


def test_un_changement_de_legende_est_journalise_sans_son_texte(
    auteur: Any, moderateur: Any, en_base: Callable[..., Any]
) -> None:
    article_id, photo, _ = publier(auteur, moderateur)

    reussi(
        moderateur.patch(
            f"{FILE}/{article_id}/photos/{photo}",
            json={"version": version_de(moderateur, article_id), "legende": "Un texte à ne pas recopier"},
        )
    )

    details = en_base(
        lambda db: db.scalar(
            select(JournalAudit.details).where(
                JournalAudit.cible_id == article_id, JournalAudit.action == "photo_modifiee"
            )
        )
    )
    assert details == {"photo_id": photo, "champs": "legende", "par_equipe": True}


def test_un_changement_vide_est_refuse_sans_rien_publier(
    auteur: Any, moderateur: Any, en_base: Callable[..., Any]
) -> None:
    article_id, photo, _ = publier(auteur, moderateur)
    avant = etat_en_base(en_base, article_id)

    reponse = moderateur.patch(
        f"{FILE}/{article_id}/photos/{photo}", json={"version": version_de(moderateur, article_id)}
    )

    assert reponse.status_code == 422
    assert etat_en_base(en_base, article_id) == avant


def test_lapercu_distingue_les_photos_de_lequipe(auteur: Any, moderateur: Any) -> None:
    article = creer_article(auteur)
    de_leleve = str(ajouter(auteur, article["id"])["photos"][0]["id"])
    soumettre(auteur, article["id"])

    photos = reussi(envoyer_equipe(moderateur, article["id"]))["photos_soumises"]

    assert {str(p["id"]): p["par_equipe"] for p in photos}[de_leleve] is False
    assert [p["par_equipe"] for p in photos if str(p["id"]) != de_leleve] == [True]


def test_un_article_retire_de_la_file_par_son_auteur_est_refuse(auteur: Any, moderateur: Any) -> None:
    article = creer_article(auteur)
    soumis = soumettre(auteur, article["id"])
    retire = reussi(auteur.post(f"{ARTICLES}/{article['id']}/retirer", json={"version": soumis["version"]}))

    reponse = envoyer_equipe(moderateur, article["id"], version=retire["version"])

    assert reponse.status_code == 409
    assert "en train de modifier" in reponse.json()["detail"]


def test_un_refus_de_droit_ne_change_rien(
    client: TestClient,
    auteur: Any,
    moderateur: Any,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    lecteur = collaborateur(client, creer_collaborateur, "lecteur", droits={("moderation", "consulter")})
    kara = collaborateur(client, creer_collaborateur, "kara", droits=MODERATION, perimetre_dre="kara")
    article_id, photo, _ = publier(auteur, moderateur)
    version = version_de(moderateur, article_id)
    avant = etat_en_base(en_base, article_id)

    assert envoyer_equipe(lecteur, article_id, version=version).status_code == 403
    assert envoyer_equipe(kara, article_id, version=version, remplace=photo).status_code == 404
    assert lecteur.delete(f"{FILE}/{article_id}/photos/{photo}", params={"version": version}).status_code == 403
    assert etat_en_base(en_base, article_id) == avant


@pytest.mark.parametrize("remplacer", [False, True])
def test_disque_indisponible_rien_nest_enregistre(
    auteur: Any,
    moderateur: Any,
    remplacer: bool,
    dossier_fichiers: Path,
    en_base: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.fichiers.stockage import Disque, StockageIndisponible

    article_id, photo, _ = publier(auteur, moderateur)
    avant = (etat_en_base(en_base, article_id), fichiers(dossier_fichiers))

    async def plein(self: Disque, cle: str, octets: bytes) -> None:
        raise StockageIndisponible

    monkeypatch.setattr(Disque, "enregistrer", plein)
    reponse = envoyer_equipe(moderateur, article_id, remplace=photo if remplacer else None)

    assert reponse.status_code == 503
    assert (etat_en_base(en_base, article_id), fichiers(dossier_fichiers)) == avant
