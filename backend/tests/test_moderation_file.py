"""La file de modération (spec 078) : les types publiés d'office à part et hors des compteurs, la recherche, les
filtres, le tri et les pages, toujours dans le périmètre du collaborateur.

Écrits avant l'écran : un compteur faux ou un filtre qui déborde du périmètre tromperait l'équipe."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.comptes.models import Utilisateur
from app.moderation import file
from app.moderation.models import Contenu, EtatContenu
from app.referentiel.models import Etablissement
from tests.commentaires import (
    ARTICLES,
    FILE,
    connecter,
    decider,
    envoyer,
    moderateur,
    publier_article,
    sans_publication_d_office,
)
from tests.partages import declare, moderateur_partages, sans_validation_d_office
from tests.photos import envoyer as envoyer_photo

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres]


@pytest.fixture
def scene(client: TestClient, creer_eleve: Callable[..., Utilisateur], creer_collaborateur: Callable[..., Any]) -> Any:
    ama = creer_eleve(prenom="Aïcha", nom="Mensah")
    kofi = creer_eleve("eleve2", affiche="Kofi de Kara", dre="kara", prenom="Kofi", nom="Agbéko")
    return {
        "ama": ama,
        "kofi": kofi,
        "nav_ama": connecter(client, "eleve1"),
        "nav_kofi": connecter(client, "eleve2"),
        "admin": moderateur_partages(client, creer_collaborateur),
    }


def soumettre(auteur: Any, titre: str, photo: bool = False, **autres: Any) -> str:
    champs = {
        "titre": titre,
        "chapo": "Notre club a installé trois points d'eau dans la cour.",
        "texte": "Parce que les mains transportent les microbes.",
        "axe_code": "sante-environnement",
        "afficher_club": True,
    } | autres
    article = auteur.post(ARTICLES, json=champs).json()
    if photo:
        assert envoyer_photo(auteur, article["id"]).status_code == 200
    version = auteur.get(f"{ARTICLES}/{article['id']}").json()["version"]
    reponse = auteur.post(f"{ARTICLES}/{article['id']}/soumettre", json={"version": version})
    assert reponse.status_code == 200, reponse.text
    return str(article["id"])


def lire(admin: Any, **filtres: Any) -> dict[str, Any]:
    reponse = admin.get(FILE, params=filtres)
    assert reponse.status_code == 200, reponse.text
    return dict(reponse.json())


def titres(admin: Any, **filtres: Any) -> list[str]:
    return [c["titre"] for c in lire(admin, **filtres)["contenus"]]


def ids(admin: Any, **filtres: Any) -> list[str]:
    return [c["id"] for c in lire(admin, **filtres)["contenus"]]


def compteurs(admin: Any) -> tuple[int, int, int]:
    bord = admin.get("/api/admin/tableau-de-bord").json()
    national = next(i["valeur"] for i in bord["indicateurs"] if i["id"] == "contenus_en_attente")
    return admin.get("/api/admin/moi").json()["contenus_a_moderer"], bord["contenus_a_moderer"], national


# Types publiés d'office ----------------------------------------------------------------------------------------


def test_commentaires_et_partages_ne_se_comptent_pas_et_se_lisent_a_part(
    scene: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    adresse = publier_article(scene["nav_ama"], scene["admin"])
    commentaire = envoyer(scene["nav_kofi"], adresse)["id"]
    partage = declare(scene["nav_kofi"], adresse, "facebook")["id"]
    article = soumettre(scene["nav_ama"], "Un article à lire")

    assert compteurs(scene["admin"]) == (1, 1, 1)
    assert ids(scene["admin"]) == [article]
    assert [c["type"] for c in lire(scene["admin"], etat="publie")["contenus"]] == ["article"]
    assert ids(scene["admin"], automatiques=True) == [partage, commentaire]
    assert ids(scene["admin"], automatiques=True, type="commentaire") == [commentaire]


def test_un_ancien_envoi_en_attente_ne_se_compte_pas_et_passe_devant(
    scene: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    adresse = publier_article(scene["nav_ama"], scene["admin"])
    with monkeypatch.context() as avant:
        sans_publication_d_office(avant)
        sans_validation_d_office(avant)
        commentaire = envoyer(scene["nav_kofi"], adresse)["id"]
        partage = declare(scene["nav_kofi"], adresse, "facebook")["id"]
    recent = envoyer(scene["nav_kofi"], adresse, "Un autre commentaire")["id"]

    assert compteurs(scene["admin"]) == (0, 0, 0)
    assert ids(scene["admin"]) == []
    assert ids(scene["admin"], automatiques=True) == [partage, commentaire, recent]
    assert ids(scene["admin"], automatiques=True, ordre="ancien") == [commentaire, partage, recent]
    # Ils se décident encore à la main.
    assert decider(scene["admin"], partage, "approuver").status_code == 200
    assert decider(scene["admin"], commentaire, "refuser", "Hors sujet.").status_code == 200


def test_retires_et_refuses_gardent_tous_les_types(scene: Any) -> None:
    adresse = publier_article(scene["nav_ama"], scene["admin"])
    partage = declare(scene["nav_kofi"], adresse, "facebook")["id"]
    decider(scene["admin"], partage, "depublier", "Faux lien.")

    assert ids(scene["admin"], etat="depublie") == [partage]
    assert ids(scene["admin"], automatiques=True) == []


# Ordre et pages ------------------------------------------------------------------------------------------------


def test_lordre_sinverse(scene: Any) -> None:
    premier, second = soumettre(scene["nav_ama"], "Premier"), soumettre(scene["nav_kofi"], "Second")

    assert ids(scene["admin"]) == [second, premier]
    assert ids(scene["admin"], ordre="ancien") == [premier, second]
    assert scene["admin"].get(FILE, params={"ordre": "hasard"}).status_code == 422


def test_les_autres_listes_suivent_la_derniere_decision(scene: Any) -> None:
    premier, second = soumettre(scene["nav_ama"], "Premier"), soumettre(scene["nav_kofi"], "Second")
    decider(scene["admin"], second, "approuver")
    decider(scene["admin"], premier, "approuver")

    assert ids(scene["admin"], etat="publie") == [premier, second]
    assert ids(scene["admin"], etat="publie", ordre="ancien") == [second, premier]


def test_les_pages_se_suivent_sans_trou_ni_doublon(
    scene: Any, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(file, "PAR_PAGE", 2)
    attendus = {soumettre(scene["nav_ama"], f"Article {n}") for n in range(3)}
    # Trois arrivées à la même seconde : l'identifiant départage.
    instant = select(Contenu.soumis_le).limit(1).scalar_subquery()
    en_base(lambda db: db.execute(update(Contenu).values(soumis_le=instant)))

    une, deux, trois = (lire(scene["admin"], page=n) for n in (1, 2, 3))

    assert (une["total"], une["page"], une["par_page"], len(une["contenus"])) == (3, 1, 2, 2)
    assert {c["id"] for c in une["contenus"] + deux["contenus"]} == attendus
    assert trois["contenus"] == []
    assert scene["admin"].get(FILE, params={"page": 0}).status_code == 422


# Recherche et filtres ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cherche", "trouve"),
    [
        ("hygiene", ["Hygiène à l'école"]),
        ("AICHA MENSAH", ["Hygiène à l'école"]),
        ("agbeko", ["Le paludisme, 100 % évitable"]),
        ("kofi de kara", ["Le paludisme, 100 % évitable"]),
        ("eleve2", ["Le paludisme, 100 % évitable"]),
        ("moustiquaire", ["Le paludisme, 100 % évitable"]),
        ("100 %", ["Le paludisme, 100 % évitable"]),
        ("100_%", []),
        # Ni les codes, ni les noms de champs.
        ("sante-environnement", []),
        ("chapo", []),
    ],
)
def test_la_recherche_lit_les_textes_et_lauteur_sans_accents(scene: Any, cherche: str, trouve: list[str]) -> None:
    soumettre(scene["nav_ama"], "Hygiène à l'école")
    soumettre(scene["nav_kofi"], "Le paludisme, 100 % évitable", texte="Dors sous une moustiquaire.")

    assert titres(scene["admin"], q=cherche) == trouve


def test_la_recherche_trouve_un_commentaire_par_le_titre_de_son_article(scene: Any) -> None:
    adresse = publier_article(scene["nav_ama"], scene["admin"], "Les vertus du moringa")
    commentaire = envoyer(scene["nav_kofi"], adresse)["id"]

    assert ids(scene["admin"], automatiques=True, q="MORINGA") == [commentaire]


def test_iesg_et_etablissement_de_lauteur(scene: Any, en_base: Callable[..., Any]) -> None:
    soumettre(scene["nav_ama"], "Golfe")
    soumettre(scene["nav_kofi"], "Kara")
    from app.eleves.models import Eleve

    lieu = en_base(
        lambda db: db.scalar(
            select(Etablissement)
            .join(Eleve, Eleve.etablissement_id == Etablissement.id)
            .where(Eleve.utilisateur_id == scene["kofi"].id)
        )
    )

    assert titres(scene["admin"], etablissement=str(lieu.id)) == ["Kara"]
    assert titres(scene["admin"], iesg=str(lieu.iesg_id)) == ["Kara"]


def test_photos_et_nouvelle_version(scene: Any) -> None:
    en_ligne = soumettre(scene["nav_ama"], "Déjà en ligne")
    decider(scene["admin"], en_ligne, "approuver")
    version = scene["nav_ama"].get(f"{ARTICLES}/{en_ligne}").json()
    champs = version["champs"] | {"titre": "Sa révision"}
    modifie = scene["nav_ama"].request("PATCH", f"{ARTICLES}/{en_ligne}", json=champs | {"version": version["version"]})
    assert modifie.status_code == 200, modifie.text
    soumis = scene["nav_ama"].post(f"{ARTICLES}/{en_ligne}/soumettre", json={"version": modifie.json()["version"]})
    assert soumis.status_code == 200, soumis.text
    soumettre(scene["nav_kofi"], "Avec photo", photo=True)

    assert titres(scene["admin"], version="nouvelle") == ["Sa révision"]
    assert titres(scene["admin"], version="premiere") == ["Avec photo"]
    assert titres(scene["admin"], photos="avec") == ["Avec photo"]
    assert titres(scene["admin"], photos="sans") == ["Sa révision"]


def test_une_revision_pas_encore_envoyee_reste_privee(scene: Any) -> None:
    article = soumettre(scene["nav_ama"], "Le moringa au lycée")
    decider(scene["admin"], article, "approuver")
    lu = scene["nav_ama"].get(f"{ARTICLES}/{article}").json()
    champs = lu["champs"] | {"titre": "Un secret", "version": lu["version"]}
    assert scene["nav_ama"].request("PATCH", f"{ARTICLES}/{article}", json=champs).status_code == 200

    # La file lit ce qui est en ligne, jamais ce que l'auteur écrit encore.
    (publie,) = lire(scene["admin"], etat="publie")["contenus"]
    assert (publie["titre"], publie["nouvelle_version"]) == ("Le moringa au lycée", False)
    assert ids(scene["admin"], etat="publie", q="moringa") == [article]
    assert ids(scene["admin"], etat="publie", q="secret") == []
    assert ids(scene["admin"], etat="publie", version="nouvelle") == []


def test_le_club_est_celui_du_contenu_ou_de_son_auteur(scene: Any, creer_club: Callable[..., Any]) -> None:
    creer_club(scene["kofi"], nom="Club Santé de Kétao")
    adresse = publier_article(scene["nav_ama"], scene["admin"])
    commentaire = envoyer(scene["nav_kofi"], adresse)["id"]
    partage = declare(scene["nav_kofi"], adresse)["id"]
    article = soumettre(scene["nav_kofi"], "Par un membre")
    soumettre(scene["nav_ama"], "Sans club")

    assert set(ids(scene["admin"], automatiques=True, club="ketao")) == {commentaire, partage}
    assert ids(scene["admin"], club="KÉTAO") == [article]
    assert ids(scene["admin"], q="ketao") == [article]
    assert ids(scene["admin"], club="tokoin") == []


def test_les_dates_bornent_lenvoi_jours_compris(scene: Any, en_base: Callable[..., Any]) -> None:
    avant, pendant = soumettre(scene["nav_ama"], "Avant"), soumettre(scene["nav_kofi"], "Pendant")
    for contenu, quand in ((avant, datetime(2026, 12, 1, 23, 59, tzinfo=UTC)),
                           (pendant, datetime(2026, 12, 2, 23, 59, 59, 999999, tzinfo=UTC))):  # fmt: skip
        en_base(lambda db, c=contenu, q=quand: db.execute(update(Contenu).where(Contenu.id == c).values(soumis_le=q)))

    assert ids(scene["admin"], du="2026-12-02", au="2026-12-02") == [pendant]
    assert ids(scene["admin"], au="2026-12-01") == [avant]
    assert ids(scene["admin"], du="2026-12-03") == []
    # Le dernier jour du calendrier n'est pas une erreur.
    assert ids(scene["admin"], au="9999-12-31") == [pendant, avant]


def test_les_filtres_se_combinent_et_restent_dans_le_perimetre(
    client: TestClient, scene: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    soumettre(scene["nav_ama"], "Paludisme au Golfe")
    kara = soumettre(scene["nav_kofi"], "Paludisme à Kara")
    regional = moderateur(client, creer_collaborateur, "regional", perimetre_dre="kara")

    assert ids(scene["admin"], q="paludisme", dre="kara", profil="eleve") == [kara]
    assert ids(scene["admin"], q="paludisme", dre="kara", profil="visiteur") == []
    assert ids(regional, q="paludisme") == [kara]
    assert ids(regional, dre="grand-lome") == []


def test_une_file_en_attente_ne_contient_que_des_contenus_en_attente(scene: Any, en_base: Callable[..., Any]) -> None:
    soumettre(scene["nav_ama"], "À lire")
    refuse = soumettre(scene["nav_kofi"], "À refuser")
    decider(scene["admin"], refuse, "refuser", "Hors sujet.")

    etats = {c["etat"] for c in lire(scene["admin"])["contenus"]}
    assert etats == {EtatContenu.en_attente.value}
    assert ids(scene["admin"], etat="refuse") == [refuse]
