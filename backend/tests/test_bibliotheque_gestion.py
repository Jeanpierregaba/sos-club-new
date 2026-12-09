"""La gestion de la bibliothèque (spec 028, puis 073) : un collaborateur prépare un brouillon ; celui qui a le droit
« approuver » le publie en un clic, sans validateur nommé ; aucun accès pour les élèves, encadreurs, présidents et
visiteurs."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.models import JournalAudit
from app.bibliotheque import gestion
from app.bibliotheque.models import VALIDATEUR_NEUTRE, CategorieRessource, EtatRessource, Ressource
from app.comptes.models import Utilisateur
from app.config import settings
from app.fichiers.stockage import Disque, StockageIndisponible
from app.notifications.models import Notification
from tests.bibliotheque import (
    GESTION,
    PREPARATION,
    PUBLICATION,
    creer_ressource,
    envoi_image,
    envoi_pdf,
    image,
    pdf,
)
from tests.conftest import MOT_DE_PASSE, Navigateur, code_totp, connecter_admin, moteur_test
from tests.quiz import connecter

INFOS = {"titre": "Guide du lavage des mains", "description": "Les bons gestes.", "categorie": "guide"}


@pytest.fixture
def gestionnaire(client: TestClient, creer_collaborateur: Callable[..., Utilisateur]) -> Utilisateur:
    utilisateur = creer_collaborateur("pedago", droits=PREPARATION)
    connecter_admin(client, "pedago")
    return utilisateur


@pytest.fixture
def publieur(client: TestClient, creer_collaborateur: Callable[..., Utilisateur]) -> Navigateur:
    creer_collaborateur("publieur", droits=PUBLICATION, double_auth=True)
    navigateur = Navigateur(client)
    corps = navigateur.post(
        "/api/comptes/connexion", json={"identifiant": "publieur", "mot_de_passe": MOT_DE_PASSE}
    ).json()
    navigateur.post("/api/comptes/connexion/code", json={"jeton": corps["jeton"], "code": code_totp()})
    return navigateur


def fichiers(dossier: Path) -> set[str]:
    racine = dossier / "ressources"
    return {p.name for p in racine.iterdir() if not p.name.startswith(".")} if racine.exists() else set()


def journal(en_base: Callable[..., Any]) -> list[str]:
    return list(
        en_base(
            lambda db: db.scalars(
                select(JournalAudit.action).where(JournalAudit.action.like("bibliotheque_%")).order_by(JournalAudit.id)
            )
        ).all()
    )


def brouillon(client: Any, infos: dict[str, Any] | None = None) -> dict[str, Any]:
    reponse = client.post(GESTION, json=infos or INFOS)
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


@pytest.fixture
def editeur(client: TestClient, creer_collaborateur: Callable[..., Utilisateur]) -> Utilisateur:
    """Prépare et publie : la spec 073 n'exige plus un second collaborateur."""
    utilisateur = creer_collaborateur("editeur", droits=PREPARATION | PUBLICATION, double_auth=True)
    connecter_admin(client, "editeur")
    return utilisateur


def pret(client: Any, infos: dict[str, Any] | None = None, *, couverture: bool = False) -> dict[str, Any]:
    corps = brouillon(client, infos)
    corps = client.put(f"{GESTION}/{corps['id']}/fichier", **envoi_pdf()).json()
    if couverture:
        corps = client.put(f"{GESTION}/{corps['id']}/couverture", **envoi_image()).json()
    return corps


# Préparer ---------------------------------------------------------------------------------------------------------


def test_le_gestionnaire_cree_et_depose_un_brouillon(
    client: TestClient, gestionnaire: Utilisateur, en_base: Callable[..., Any], dossier_fichiers: Path
) -> None:
    corps = brouillon(client)
    assert corps["etat"] == "brouillon"
    assert corps["peut_publier"] is False
    assert corps["fichier_octets"] is None

    corps = client.put(f"{GESTION}/{corps['id']}/fichier", **envoi_pdf(pdf(3))).json()

    assert corps["pages"] == 3
    # Le PDF gardé est celui que le contrôle a réécrit ; sa taille est celle du fichier stocké.
    [stocke] = fichiers(dossier_fichiers)
    assert corps["fichier_octets"] == (dossier_fichiers / "ressources" / stocke).stat().st_size
    assert journal(en_base) == ["bibliotheque_creee", "bibliotheque_fichier_depose"]
    assert not {"validateur_nom", "validateur_qualite", "soumis_le"} & corps.keys()


@pytest.mark.parametrize(
    "infos",
    [
        {**INFOS, "titre": ""},
        {**INFOS, "titre": "x" * 151},
        {**INFOS, "description": "x" * 501},
        {**INFOS, "categorie": "video"},
        {**INFOS, "axe_code": "inconnu"},
        {**INFOS, "parution": "x" * 61},
    ],
)
def test_des_informations_invalides_sont_refusees(
    client: TestClient, gestionnaire: Utilisateur, infos: dict[str, Any]
) -> None:
    assert client.post(GESTION, json=infos).status_code == 422


def test_la_parution_ne_vaut_que_pour_un_magazine(client: TestClient, gestionnaire: Utilisateur) -> None:
    guide = brouillon(client, {**INFOS, "parution": "N° 12"})
    magazine = brouillon(client, {**INFOS, "categorie": "magazine", "parution": "N° 12 — octobre 2026"})

    assert guide["parution"] is None
    assert magazine["parution"] == "N° 12 — octobre 2026"


@pytest.mark.parametrize(
    "octets",
    [b"Bonjour", b"\x89PNG\r\n\x1a\n" + b"\x00" * 64, pdf(javascript=True)],
    ids=["texte", "image-renommee", "javascript"],
)
def test_un_fichier_refuse_ne_laisse_rien(
    client: TestClient, gestionnaire: Utilisateur, dossier_fichiers: Path, octets: bytes
) -> None:
    corps = brouillon(client)

    reponse = client.put(f"{GESTION}/{corps['id']}/fichier", **envoi_pdf(octets))

    assert reponse.status_code == 422
    assert fichiers(dossier_fichiers) == set()


def test_le_message_dit_pourquoi_un_pdf_est_refuse(client: TestClient, gestionnaire: Utilisateur) -> None:
    corps = brouillon(client)

    reponse = client.put(f"{GESTION}/{corps['id']}/fichier", **envoi_pdf(pdf(javascript=True)))

    assert "JavaScript" in reponse.json()["detail"]


def test_un_pdf_trop_lourd_est_refuse(
    client: TestClient, gestionnaire: Utilisateur, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "ressource_octets_max", 500)
    corps = brouillon(client)

    reponse = client.put(f"{GESTION}/{corps['id']}/fichier", **envoi_pdf(pdf(3)))

    assert reponse.status_code == 413
    assert "Mo" in reponse.json()["detail"]


def test_remplacer_le_pdf_efface_lancien(client: TestClient, gestionnaire: Utilisateur, dossier_fichiers: Path) -> None:
    corps = pret(client)
    avant = fichiers(dossier_fichiers)

    corps = client.put(f"{GESTION}/{corps['id']}/fichier", **envoi_pdf(pdf(5))).json()

    apres = fichiers(dossier_fichiers)
    assert corps["pages"] == 5
    assert len(apres) == 1
    assert apres != avant


def test_la_couverture_se_depose_et_se_retire(
    client: TestClient, gestionnaire: Utilisateur, dossier_fichiers: Path
) -> None:
    corps = pret(client)

    corps = client.put(f"{GESTION}/{corps['id']}/couverture", **envoi_image()).json()

    assert corps["a_couverture"] is True
    assert len(fichiers(dossier_fichiers)) == 3
    lue = client.get(f"{GESTION}/{corps['id']}/couverture/vignette")
    assert lue.status_code == 200
    assert lue.headers["content-type"] == "image/webp"

    corps = client.delete(f"{GESTION}/{corps['id']}/couverture").json()

    assert corps["a_couverture"] is False
    assert len(fichiers(dossier_fichiers)) == 1


def test_une_couverture_illisible_est_refusee(client: TestClient, gestionnaire: Utilisateur) -> None:
    corps = pret(client)

    assert client.put(f"{GESTION}/{corps['id']}/couverture", **envoi_image(b"pas une image")).status_code == 422


def test_le_stockage_indisponible_repond_503_sans_rien_changer(
    client: TestClient, gestionnaire: Utilisateur, monkeypatch: pytest.MonkeyPatch, en_base: Callable[..., Any]
) -> None:
    corps = brouillon(client)

    async def panne(self: Disque, cle: str, octets: bytes) -> None:
        raise StockageIndisponible

    monkeypatch.setattr(Disque, "enregistrer", panne)

    reponse = client.put(f"{GESTION}/{corps['id']}/fichier", **envoi_pdf())

    assert reponse.status_code == 503
    ressource = en_base(lambda db: db.get(Ressource, corps["id"]))
    assert ressource.fichier_cle is None


# Publier ----------------------------------------------------------------------------------------------------------


def test_qui_a_le_droit_publie_aussitot_sans_validateur(
    client: TestClient, gestionnaire: Utilisateur, publieur: Navigateur, en_base: Callable[..., Any]
) -> None:
    corps = pret(client)
    assert publieur.get(f"{GESTION}/{corps['id']}").json()["peut_publier"] is True

    reponse = publieur.post(f"{GESTION}/{corps['id']}/publier")

    assert reponse.status_code == 200, reponse.text
    publiee = reponse.json()
    assert (publiee["etat"], publiee["deja_publiee"]) == ("publie", True)
    assert publiee["publie_le"] is not None
    assert journal(en_base)[-1] == "bibliotheque_publiee"
    [avis] = en_base(lambda db: db.scalars(select(Notification).where(Notification.utilisateur_id == gestionnaire.id)))
    assert (avis.type, avis.lien) == ("bibliotheque_decision", f"/admin/bibliotheque/{corps['id']}")
    publique = next(r for r in client.get("/api/bibliotheque").json()["ressources"] if r["id"] == corps["id"])
    assert not {"validateur_nom", "validateur_qualite"} & publique.keys()
    ressource = en_base(lambda db: db.get(Ressource, corps["id"]))
    # Un validateur neutre, jamais renvoyé, pour que l'API d'avant la spec 073 lise encore la ligne (retour arrière).
    assert (ressource.validateur_nom, ressource.validateur_qualite) == tuple(VALIDATEUR_NEUTRE.values())


def test_on_publie_ce_quon_a_prepare(client: TestClient, editeur: Utilisateur, en_base: Callable[..., Any]) -> None:
    corps = pret(client)
    assert corps["peut_publier"] is True

    reponse = client.post(f"{GESTION}/{corps['id']}/publier")

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["etat"] == "publie"
    # Personne d'autre n'a préparé la ressource : aucune notification.
    assert en_base(lambda db: db.scalars(select(Notification))).all() == []


def test_le_super_administrateur_publie(client: TestClient, creer_collaborateur: Callable[..., Utilisateur]) -> None:
    creer_collaborateur("chef", super_admin=True, double_auth=True)
    connecter_admin(client, "chef")
    corps = pret(client)

    assert client.post(f"{GESTION}/{corps['id']}/publier").json()["etat"] == "publie"


def test_une_ressource_sans_fichier_ne_se_publie_pas(client: TestClient, editeur: Utilisateur) -> None:
    corps = brouillon(client)

    reponse = client.post(f"{GESTION}/{corps['id']}/publier")

    assert reponse.status_code == 422
    assert reponse.json()["detail"] == "Dépose d'abord le PDF de la ressource."
    assert client.get(f"{GESTION}/{corps['id']}").json()["etat"] == "brouillon"


def test_un_magazine_sans_couverture_ne_se_publie_pas(client: TestClient, editeur: Utilisateur) -> None:
    corps = pret(client, {**INFOS, "categorie": "magazine"})

    reponse = client.post(f"{GESTION}/{corps['id']}/publier")

    assert reponse.status_code == 422
    assert "couverture" in reponse.json()["detail"]
    corps = client.put(f"{GESTION}/{corps['id']}/couverture", **envoi_image()).json()
    assert client.post(f"{GESTION}/{corps['id']}/publier").status_code == 200


@pytest.mark.parametrize("etat", [EtatRessource.publie, EtatRessource.depublie])
def test_seul_un_brouillon_se_publie(
    client: TestClient, editeur: Utilisateur, en_base: Callable[..., Any], etat: EtatRessource
) -> None:
    ressource = creer_ressource(en_base, etat=etat)

    assert client.post(f"{GESTION}/{ressource.id}/publier").status_code == 409


@pytest.mark.parametrize("chemin", ["soumettre", "approuver", "refuser"])
def test_lancienne_file_de_validation_nexiste_plus(client: TestClient, editeur: Utilisateur, chemin: str) -> None:
    corps = pret(client)

    assert client.post(f"{GESTION}/{corps['id']}/{chemin}", json={}).status_code in (404, 405)


def test_depublier_puis_reprendre_et_republier(
    client: TestClient, gestionnaire: Utilisateur, publieur: Navigateur, en_base: Callable[..., Any]
) -> None:
    corps = pret(client)
    publieur.post(f"{GESTION}/{corps['id']}/publier")

    reponse = publieur.post(f"{GESTION}/{corps['id']}/depublier", json={"motif": "Chiffres à mettre à jour."})

    assert reponse.json()["etat"] == "depublie"
    avis = en_base(lambda db: db.scalars(select(Notification).where(Notification.utilisateur_id == gestionnaire.id)))
    assert [a.message for a in avis.all()][-1] == "Chiffres à mettre à jour."
    assert client.post(f"{GESTION}/{corps['id']}/reprendre").json()["etat"] == "brouillon"
    assert client.put(f"{GESTION}/{corps['id']}/fichier", **envoi_pdf(pdf(4))).status_code == 200
    assert publieur.post(f"{GESTION}/{corps['id']}/publier").json()["pages"] == 4


def test_seule_une_ressource_depubliee_se_reprend(
    client: TestClient, gestionnaire: Utilisateur, en_base: Callable[..., Any]
) -> None:
    for etat in (EtatRessource.brouillon, EtatRessource.publie):
        ressource = creer_ressource(en_base, etat=etat)
        assert client.post(f"{GESTION}/{ressource.id}/reprendre").status_code == 409


def test_deux_publications_simultanees_une_seule_passe(
    client: TestClient,
    gestionnaire: Utilisateur,
    creer_collaborateur: Callable[..., Utilisateur],
) -> None:
    corps = pret(client)
    premier = creer_collaborateur("pub1", droits=PUBLICATION, double_auth=True)
    second = creer_collaborateur("pub2", droits=PUBLICATION, double_auth=True)

    async def decider(qui: Utilisateur) -> str:
        async with AsyncSession(moteur_test, expire_on_commit=False) as db:
            try:
                await gestion.publier(db, await acces_de(qui)(db), corps["id"], "test")
                await asyncio.sleep(0.2)
                await db.commit()
                return "ok"
            except gestion.EtatInvalide:
                return "conflit"

    async def scenario() -> list[str]:
        return await asyncio.gather(decider(premier), decider(second))

    assert sorted(asyncio.run(scenario())) == ["conflit", "ok"]


def test_une_ressource_publiee_ne_se_modifie_pas(
    client: TestClient, gestionnaire: Utilisateur, en_base: Callable[..., Any]
) -> None:
    ressource = creer_ressource(en_base, etat=EtatRessource.publie, couverture=True)
    rid = ressource.id

    assert client.put(f"{GESTION}/{rid}", json={**INFOS, "titre": "Autre"}).status_code == 409
    assert client.put(f"{GESTION}/{rid}/fichier", **envoi_pdf()).status_code == 409
    assert client.put(f"{GESTION}/{rid}/couverture", **envoi_image()).status_code == 409
    assert client.delete(f"{GESTION}/{rid}/couverture").status_code == 409
    assert client.delete(f"{GESTION}/{rid}").status_code == 409


def acces_de(qui: Utilisateur) -> Any:
    async def construire(db: AsyncSession) -> Acces:
        from app.admin.models import Collaborateur

        collaborateur = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == qui.id))
        return Acces(utilisateur=qui, collaborateur=collaborateur)  # type: ignore[arg-type]

    return construire


def test_deux_depots_simultanes_ne_gardent_quun_fichier(
    client: TestClient, gestionnaire: Utilisateur, en_base: Callable[..., Any], dossier_fichiers: Path
) -> None:
    from app.fichiers import pdf as controle

    corps = brouillon(client)

    async def deposer(pages: int) -> None:
        infos = await controle.examiner(pdf(pages))
        async with AsyncSession(moteur_test, expire_on_commit=False) as db:
            await gestion.deposer_fichier(db, await acces_de(gestionnaire)(db), corps["id"], infos, "test")

    async def scenario() -> None:
        await asyncio.gather(deposer(2), deposer(4))

    asyncio.run(scenario())

    ressource = en_base(lambda db: db.get(Ressource, corps["id"]))
    # Le dernier validé l'emporte ; le fichier de l'autre a été libéré et effacé.
    assert fichiers(dossier_fichiers) == {ressource.fichier_cle.split("/")[1]}
    assert ressource.pages in (2, 4)


# Relire et supprimer ------------------------------------------------------------------------------------------------


def test_le_publieur_relit_le_pdf_dun_brouillon_sans_le_compter(
    client: TestClient, gestionnaire: Utilisateur, publieur: Navigateur, en_base: Callable[..., Any]
) -> None:
    corps = pret(client)

    reponse = publieur.get(f"{GESTION}/{corps['id']}/fichier")

    assert reponse.status_code == 200
    assert reponse.headers["content-type"] == "application/pdf"
    assert reponse.content.startswith(b"%PDF-")
    assert en_base(lambda db: db.get(Ressource, corps["id"])).telechargements == 0


def test_la_liste_se_filtre_par_etat(
    client: TestClient, gestionnaire: Utilisateur, en_base: Callable[..., Any]
) -> None:
    creer_ressource(en_base, etat=EtatRessource.brouillon, titre="En préparation")
    creer_ressource(en_base, etat=EtatRessource.publie, titre="En ligne", categorie=CategorieRessource.fiche)

    tout = client.get(GESTION).json()["ressources"]
    brouillons = client.get(GESTION, params={"etat": "brouillon"}).json()["ressources"]

    assert {r["titre"] for r in tout} == {"En préparation", "En ligne"}
    assert [r["titre"] for r in brouillons] == ["En préparation"]
    assert client.get(GESTION, params={"etat": "soumis"}).status_code == 422


def test_supprimer_un_brouillon_jamais_publie_efface_ses_fichiers(
    client: TestClient, gestionnaire: Utilisateur, dossier_fichiers: Path, en_base: Callable[..., Any]
) -> None:
    corps = pret(client, couverture=True)

    reponse = client.delete(f"{GESTION}/{corps['id']}")

    assert reponse.status_code == 204
    assert fichiers(dossier_fichiers) == set()
    assert en_base(lambda db: db.get(Ressource, corps["id"])) is None
    assert client.get(f"{GESTION}/{corps['id']}").status_code == 404
    assert journal(en_base)[-1] == "bibliotheque_supprimee"


def test_une_ressource_deja_publiee_ne_se_supprime_pas(
    client: TestClient, gestionnaire: Utilisateur, en_base: Callable[..., Any], dossier_fichiers: Path
) -> None:
    ressource = creer_ressource(en_base, etat=EtatRessource.depublie)
    client.post(f"{GESTION}/{ressource.id}/reprendre")

    reponse = client.delete(f"{GESTION}/{ressource.id}")

    assert reponse.status_code == 409
    assert len(fichiers(dossier_fichiers)) == 1


# Droits -----------------------------------------------------------------------------------------------------------

ROUTES = [
    ("get", GESTION, None),
    ("post", GESTION, {"json": INFOS}),
    ("get", f"{GESTION}/{{id}}", None),
    ("put", f"{GESTION}/{{id}}", {"json": INFOS}),
    ("delete", f"{GESTION}/{{id}}", None),
    ("put", f"{GESTION}/{{id}}/fichier", envoi_pdf()),
    ("put", f"{GESTION}/{{id}}/couverture", envoi_image(image())),
    ("delete", f"{GESTION}/{{id}}/couverture", None),
    ("get", f"{GESTION}/{{id}}/fichier", None),
    ("get", f"{GESTION}/{{id}}/couverture/grande", None),
    ("post", f"{GESTION}/{{id}}/reprendre", None),
    ("post", f"{GESTION}/{{id}}/publier", None),
    ("post", f"{GESTION}/{{id}}/depublier", {"json": {"motif": "Pour voir."}}),
]


@pytest.mark.parametrize("role", ["visiteur", "eleve", "president", "encadreur"])
@pytest.mark.parametrize(("methode", "chemin", "options"), ROUTES)
def test_les_comptes_hors_equipe_ny_ont_pas_acces(
    client: TestClient,
    creer_eleve: Callable[..., Utilisateur],
    creer_encadreur: Callable[..., Utilisateur],
    creer_club: Callable[..., Any],
    en_base: Callable[..., Any],
    role: str,
    methode: str,
    chemin: str,
    options: dict[str, Any] | None,
) -> None:
    ressource = creer_ressource(en_base, etat=EtatRessource.brouillon, couverture=True)
    if role == "encadreur":
        creer_encadreur("kodjo")
        connecter(client, "kodjo")
    elif role != "visiteur":
        eleve = creer_eleve("ama")
        if role == "president":
            creer_club(eleve)
        connecter(client, "ama")

    reponse = getattr(client, methode)(chemin.format(id=ressource.id), **(options or {}))

    assert reponse.status_code == (401 if role == "visiteur" else 403)
    apres = en_base(lambda db: db.get(Ressource, ressource.id))
    assert (apres.etat, apres.version) == (EtatRessource.brouillon, ressource.version)


@pytest.mark.parametrize(
    ("droits", "methode", "chemin", "options"),
    [
        ({("bibliotheque", "consulter")}, "post", GESTION, {"json": INFOS}),
        ({("bibliotheque", "consulter")}, "put", f"{GESTION}/{{id}}/fichier", envoi_pdf()),
        ({("bibliotheque", "consulter"), ("bibliotheque", "creer")}, "post", f"{GESTION}/{{id}}/reprendre", None),
        (PREPARATION, "post", f"{GESTION}/{{id}}/publier", None),
        (PREPARATION, "post", f"{GESTION}/{{id}}/depublier", {"json": {"motif": "Pour voir."}}),
        ({("quiz", "consulter")}, "get", GESTION, None),
    ],
)
def test_un_collaborateur_sans_le_droit_est_refuse(
    client: TestClient,
    creer_collaborateur: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
    droits: set[tuple[str, str]],
    methode: str,
    chemin: str,
    options: dict[str, Any] | None,
) -> None:
    ressource = creer_ressource(en_base, etat=EtatRessource.brouillon)
    creer_collaborateur("partiel", droits=droits)
    connecter_admin(client, "partiel")

    reponse = getattr(client, methode)(chemin.format(id=ressource.id), **(options or {}))

    assert reponse.status_code == 403


def test_publier_exige_la_double_authentification(
    client: TestClient, creer_collaborateur: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    ressource = creer_ressource(en_base, etat=EtatRessource.brouillon)
    creer_collaborateur("sans2fa", droits=PUBLICATION)
    connecter_admin(client, "sans2fa")

    reponse = client.post(f"{GESTION}/{ressource.id}/publier")

    assert reponse.status_code == 403
    assert "double authentification" in reponse.json()["detail"]


# Migration (spec 073) ---------------------------------------------------------------------------------------------


def test_la_migration_remet_les_soumis_en_brouillon_et_retire_le_droit_de_soumettre(
    creer_collaborateur: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    from alembic.config import Config
    from sqlalchemy import text

    from alembic import command
    from app.admin.models import Permission

    attente = creer_ressource(en_base, etat=EtatRessource.brouillon, titre="En attente")
    ancienne = creer_ressource(en_base, etat=EtatRessource.publie, titre="Déjà en ligne")
    creer_collaborateur("prep", droits={("bibliotheque", "consulter"), ("bibliotheque", "soumettre")})
    configuration = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    command.downgrade(configuration, "6484608bed7a")
    try:

        async def soumettre(db: AsyncSession) -> None:
            await db.execute(text("UPDATE ressource SET etat = 'soumis' WHERE id = :id"), {"id": attente.id})

        en_base(soumettre)
    finally:
        command.upgrade(configuration, "head")

    etats = dict(en_base(lambda db: db.execute(select(Ressource.titre, Ressource.etat))).all())
    assert etats == {"En attente": EtatRessource.brouillon, "Déjà en ligne": EtatRessource.publie}
    # Le validateur déjà saisi reste en base, comme historique.
    assert en_base(lambda db: db.get(Ressource, ancienne.id)).validateur_nom == "Dr Afi Mensah"
    droits = en_base(lambda db: db.scalars(select(Permission.action).where(Permission.module == "bibliotheque"))).all()
    assert [str(d) for d in droits] == ["consulter"]


def test_la_migration_donne_le_tableau_de_bord_a_un_role_qui_navait_que_soumettre(
    creer_collaborateur: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    from uuid import uuid7

    from alembic.config import Config
    from sqlalchemy import text

    from alembic import command
    from app.admin.models import Collaborateur, Permission, PermissionRole

    suiveur = creer_collaborateur("suiveur", droits={("bibliotheque", "soumettre")})
    role = uuid7()
    configuration = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    command.downgrade(configuration, "6484608bed7a")
    try:

        async def role_seul(db: AsyncSession) -> None:
            await db.execute(
                text("INSERT INTO role_collaborateur (id, nom, nom_normalise) VALUES (:id, 'Dépôt', 'depot')"),
                {"id": role},
            )
            await db.execute(
                text("INSERT INTO permission_role (role_id, module, action) VALUES (:id, 'bibliotheque', 'soumettre')"),
                {"id": role},
            )
            await db.execute(
                text("UPDATE collaborateur SET role_id = :id, sur_mesure = false WHERE utilisateur_id = :u"),
                {"id": role, "u": suiveur.id},
            )

        en_base(role_seul)
    finally:
        command.upgrade(configuration, "head")

    du_role = en_base(
        lambda db: db.execute(
            select(PermissionRole.module, PermissionRole.action).where(PermissionRole.role_id == role)
        )
    ).all()
    assert [(m, str(a)) for m, a in du_role] == [("tableau_de_bord", "consulter")]
    collaborateur = en_base(
        lambda db: db.scalar(select(Collaborateur.id).where(Collaborateur.utilisateur_id == suiveur.id))
    )
    droits = en_base(
        lambda db: db.execute(
            select(Permission.module, Permission.action).where(Permission.collaborateur_id == collaborateur)
        )
    ).all()
    assert [(m, str(a)) for m, a in droits] == [("tableau_de_bord", "consulter")]
