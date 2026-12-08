"""Les annonces en popup (spec 069) : créées par l'équipe, affichées sur le site pendant leur période, une seule à la
fois ; l'image n'est servie au public que pendant l'affichage."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.admin.models import JournalAudit
from app.comptes.models import Utilisateur
from tests.bibliotheque import image
from tests.conftest import MOT_DE_PASSE, connecter_admin

ADMIN = "/api/admin/annonces"
PUBLIC = "/api/annonces"
TOUS = {("annonces", "consulter"), ("annonces", "creer"), ("annonces", "modifier")}


def instant(heures: float) -> str:
    return (datetime.now(UTC) + timedelta(hours=heures)).isoformat()


def champs(**autres: Any) -> dict[str, Any]:
    return {
        "titre": "Finale du championnat",
        "texte_alternatif": "Finale nationale Génie Imhotep, samedi 14 mars à Lomé",
        "debut": instant(-1),
        "fin": instant(24),
        **autres,
    }


def envoi(octets: bytes | None = None) -> dict[str, Any]:
    return {"fichier": ("affiche.jpg", octets if octets is not None else image(), "image/jpeg")}


def creer(client: TestClient, **autres: Any) -> dict[str, Any]:
    reponse = client.post(ADMIN, data=champs(**autres), files=envoi())
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


def images_stockees(dossier: Path) -> set[str]:
    racine = dossier / "annonces"
    return {p.name for p in racine.iterdir() if not p.name.startswith(".")} if racine.exists() else set()


def journal(en_base: Callable[..., Any]) -> list[str]:
    return list(
        en_base(
            lambda db: db.scalars(
                select(JournalAudit.action).where(JournalAudit.action.like("annonce_%")).order_by(JournalAudit.id)
            )
        ).all()
    )


@pytest.fixture
def equipe(client: TestClient, creer_collaborateur: Callable[..., Utilisateur]) -> Utilisateur:
    utilisateur = creer_collaborateur("com", droits=TOUS, double_auth=True)
    connecter_admin(client, "com")
    return utilisateur


# Créer et afficher ------------------------------------------------------------------------------------------------


def test_lequipe_cree_une_annonce_affichee_aussitot(
    client: TestClient, equipe: Utilisateur, en_base: Callable[..., Any], dossier_fichiers: Path
) -> None:
    annonce = creer(client, lien="/agenda")

    assert annonce["etat"] == "en_cours"
    assert annonce["lien"] == "/agenda"
    stockees = images_stockees(dossier_fichiers)
    assert len(stockees) == 2
    assert all(nom.endswith(".webp") for nom in stockees)
    assert journal(en_base) == ["annonce_creee"]

    public = client.get(f"{PUBLIC}/en-cours").json()
    assert public["id"] == annonce["id"]
    assert public["texte_alternatif"] == "Finale nationale Génie Imhotep, samedi 14 mars à Lomé"
    assert public["lien"] == "/agenda"
    assert "titre" not in public
    servie = client.get(public["image"])
    assert servie.status_code == 200
    assert servie.headers["content-type"] == "image/webp"
    assert servie.headers["x-content-type-options"] == "nosniff"
    assert servie.content.startswith(b"RIFF")
    assert client.get(annonce["vignette"]).status_code == 200


def test_sans_annonce_le_site_ne_recoit_rien(client: TestClient) -> None:
    reponse = client.get(f"{PUBLIC}/en-cours")

    assert reponse.status_code == 200
    assert reponse.json() is None


@pytest.mark.parametrize(("debut", "fin", "etat"), [(2, 24, "programmee"), (-24, -1, "terminee")])
def test_une_annonce_hors_periode_nest_ni_renvoyee_ni_servie(
    client: TestClient, equipe: Utilisateur, debut: float, fin: float, etat: str
) -> None:
    annonce = creer(client, debut=instant(debut), fin=instant(fin))

    assert annonce["etat"] == etat
    assert client.get(f"{PUBLIC}/en-cours").json() is None
    assert client.get(f"{PUBLIC}/{annonce['id']}/image/grande").status_code == 404
    # L'équipe garde l'aperçu.
    assert client.get(annonce["image"]).status_code == 200


def test_si_deux_annonces_se_chevauchent_la_plus_recente_safiche(client: TestClient, equipe: Utilisateur) -> None:
    ancienne = creer(client, debut=instant(-5), fin=instant(48))
    recente = creer(client, debut=instant(-1), fin=instant(5))

    assert client.get(f"{PUBLIC}/en-cours").json()["id"] == recente["id"]
    assert client.get(f"{PUBLIC}/{ancienne['id']}/image/grande").status_code == 404


def test_arreter_retire_aussitot_lannonce(client: TestClient, equipe: Utilisateur, en_base: Callable[..., Any]) -> None:
    annonce = creer(client)

    reponse = client.post(f"{ADMIN}/{annonce['id']}/arreter", params={"version": annonce["version"]})

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["etat"] == "terminee"
    assert client.get(f"{PUBLIC}/en-cours").json() is None
    assert journal(en_base)[-1] == "annonce_arretee"
    # Déjà terminée : rien à arrêter.
    second = client.post(f"{ADMIN}/{annonce['id']}/arreter", params={"version": reponse.json()["version"]})
    assert second.status_code == 409


def test_une_annonce_programmee_ne_sarrete_pas_elle_garde_ses_dates(client: TestClient, equipe: Utilisateur) -> None:
    annonce = creer(client, debut=instant(2), fin=instant(24))

    reponse = client.post(f"{ADMIN}/{annonce['id']}/arreter", params={"version": annonce["version"]})

    assert reponse.status_code == 409
    assert "pas encore commencé" in reponse.json()["detail"]
    relue = client.get(ADMIN).json()["annonces"][0]
    assert (relue["debut"], relue["fin"], relue["version"]) == (annonce["debut"], annonce["fin"], annonce["version"])


# Validation -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("autres", "message"),
    [
        ({"debut": instant(5), "fin": instant(1)}, "après son début"),
        ({"lien": "http://exemple.tg"}, "https://"),
        ({"lien": "//exemple.tg/piege"}, "https://"),
        ({"lien": "javascript:alert(1)"}, "https://"),
        ({"lien": "/agenda avec espace"}, "https://"),
        ({"lien": "/\\exemple.tg/piege"}, "https://"),
    ],
)
def test_une_periode_ou_un_lien_invalide_est_refuse(
    client: TestClient, equipe: Utilisateur, dossier_fichiers: Path, autres: dict[str, Any], message: str
) -> None:
    reponse = client.post(ADMIN, data=champs(**autres), files=envoi())

    assert reponse.status_code == 422
    assert message in reponse.json()["detail"]
    assert images_stockees(dossier_fichiers) == set()


@pytest.mark.parametrize(
    "autres",
    [
        {"texte_alternatif": "  "},
        {"titre": ""},
        {"texte_alternatif": "x" * 301},
        {"debut": "demain"},
        # Sans fuseau, l'heure serait ambiguë : refusée.
        {"debut": "2026-12-08T10:00"},
    ],
)
def test_des_champs_invalides_sont_refuses(client: TestClient, equipe: Utilisateur, autres: dict[str, Any]) -> None:
    assert client.post(ADMIN, data=champs(**autres), files=envoi()).status_code == 422


def test_une_image_illisible_est_refusee(client: TestClient, equipe: Utilisateur, dossier_fichiers: Path) -> None:
    reponse = client.post(ADMIN, data=champs(), files=envoi(b"pas une image"))

    assert reponse.status_code == 422
    assert images_stockees(dossier_fichiers) == set()


def test_un_lien_vide_devient_aucun_lien(client: TestClient, equipe: Utilisateur) -> None:
    assert creer(client, lien="  ")["lien"] is None


# Modifier ---------------------------------------------------------------------------------------------------------


def test_modifier_change_la_version_et_se_journalise(
    client: TestClient, equipe: Utilisateur, en_base: Callable[..., Any]
) -> None:
    annonce = creer(client)
    entree = {**champs(), "lien": "https://clubsante.org/finale", "version": annonce["version"]}
    entree["debut"], entree["fin"] = annonce["debut"], annonce["fin"]

    reponse = client.put(f"{ADMIN}/{annonce['id']}", json=entree)

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["lien"] == "https://clubsante.org/finale"
    assert reponse.json()["version"] > annonce["version"]
    assert client.get(f"{PUBLIC}/en-cours").json()["version"] == reponse.json()["version"]
    [*_, derniere] = en_base(
        lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action == "annonce_modifiee"))
    ).all()
    assert derniere.details["champs"] == ["lien"]


def test_une_version_perimee_est_refusee(client: TestClient, equipe: Utilisateur) -> None:
    annonce = creer(client)
    entree = {**champs(), "version": annonce["version"]}
    assert client.put(f"{ADMIN}/{annonce['id']}", json={**entree, "titre": "Premier titre"}).status_code == 200

    reponse = client.put(f"{ADMIN}/{annonce['id']}", json={**entree, "titre": "Second titre"})

    assert reponse.status_code == 409
    assert reponse.json()["detail"] == "Cette annonce a changé depuis que tu l'as ouverte : recharge la page."
    assert client.delete(f"{ADMIN}/{annonce['id']}", params={"version": annonce["version"]}).status_code == 409


def test_remplacer_limage_efface_lancienne_et_change_la_version(
    client: TestClient, equipe: Utilisateur, en_base: Callable[..., Any], dossier_fichiers: Path
) -> None:
    annonce = creer(client)
    avant = images_stockees(dossier_fichiers)

    reponse = client.put(
        f"{ADMIN}/{annonce['id']}/image",
        data={"version": str(annonce["version"])},
        files=envoi(image("PNG", (1200, 600))),
    )

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["version"] > annonce["version"]
    apres = images_stockees(dossier_fichiers)
    assert len(apres) == 2
    assert apres.isdisjoint(avant)
    assert journal(en_base)[-1] == "annonce_image_remplacee"


def test_remplacer_limage_avec_une_version_perimee_ne_laisse_rien(
    client: TestClient, equipe: Utilisateur, dossier_fichiers: Path
) -> None:
    annonce = creer(client)
    avant = images_stockees(dossier_fichiers)

    reponse = client.put(f"{ADMIN}/{annonce['id']}/image", data={"version": str(annonce["version"] + 1)}, files=envoi())

    assert reponse.status_code == 409
    assert images_stockees(dossier_fichiers) == avant


def test_supprimer_efface_lannonce_et_ses_images(
    client: TestClient, equipe: Utilisateur, en_base: Callable[..., Any], dossier_fichiers: Path
) -> None:
    annonce = creer(client)

    reponse = client.delete(f"{ADMIN}/{annonce['id']}", params={"version": annonce["version"]})

    assert reponse.status_code == 204
    assert images_stockees(dossier_fichiers) == set()
    assert client.get(f"{PUBLIC}/en-cours").json() is None
    assert client.get(ADMIN).json()["annonces"] == []
    assert journal(en_base)[-1] == "annonce_supprimee"


def test_une_annonce_inconnue_repond_404(client: TestClient, equipe: Utilisateur) -> None:
    inconnue = "01a254e3-ffc1-760a-96d3-937e40560bf4"
    assert client.get(f"{ADMIN}/{inconnue}/image/grande").status_code == 404
    assert client.delete(f"{ADMIN}/{inconnue}", params={"version": 1}).status_code == 404
    assert client.get(f"{PUBLIC}/{inconnue}/image/grande").status_code == 404


# Droits -----------------------------------------------------------------------------------------------------------


def test_sans_le_droit_tout_est_refuse(
    client: TestClient, creer_collaborateur: Callable[..., Utilisateur], equipe: Utilisateur
) -> None:
    annonce = creer(client)
    creer_collaborateur("lecteur", droits={("annonces", "consulter")})
    connecter_admin(client, "lecteur")

    assert client.get(ADMIN).status_code == 200
    assert client.post(ADMIN, data=champs(), files=envoi()).status_code == 403
    assert client.put(f"{ADMIN}/{annonce['id']}", json={**champs(), "version": annonce["version"]}).status_code == 403
    remplacement = client.put(f"{ADMIN}/{annonce['id']}/image", data={"version": annonce["version"]}, files=envoi())
    assert remplacement.status_code == 403
    assert client.post(f"{ADMIN}/{annonce['id']}/arreter", params={"version": annonce["version"]}).status_code == 403
    assert client.delete(f"{ADMIN}/{annonce['id']}", params={"version": annonce["version"]}).status_code == 403

    creer_collaborateur("autre", droits={("bibliotheque", "consulter")})
    connecter_admin(client, "autre")
    assert client.get(ADMIN).status_code == 403
    assert client.get(annonce["image"]).status_code == 403


def test_un_collaborateur_de_dre_na_pas_acces(
    client: TestClient, creer_collaborateur: Callable[..., Utilisateur], equipe: Utilisateur
) -> None:
    annonce = creer(client)
    creer_collaborateur("regional", droits=TOUS, double_auth=True, perimetre_dre="grand-lome")
    connecter_admin(client, "regional")

    assert client.get(ADMIN).status_code == 403
    assert client.post(ADMIN, data=champs(), files=envoi()).status_code == 403
    assert client.post(f"{ADMIN}/{annonce['id']}/arreter", params={"version": annonce["version"]}).status_code == 403


def test_creer_exige_la_double_authentification(
    client: TestClient, creer_collaborateur: Callable[..., Utilisateur]
) -> None:
    creer_collaborateur("sans2fa", droits=TOUS)
    connecter_admin(client, "sans2fa")

    reponse = client.post(ADMIN, data=champs(), files=envoi())

    assert reponse.status_code == 403
    assert "double authentification" in reponse.json()["detail"]


def test_un_eleve_na_pas_acces_a_la_gestion(client: TestClient, creer_utilisateur: Callable[..., Utilisateur]) -> None:
    creer_utilisateur("eleve")
    client.post("/api/comptes/connexion", json={"identifiant": "eleve", "mot_de_passe": MOT_DE_PASSE})

    assert client.get(ADMIN).status_code in (401, 403)
