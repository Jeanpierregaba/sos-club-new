# ruff: noqa: F811
"""Rapports d'activité par axe (spec 056) : création, page d'un axe, compteurs et confidentialité. Partie critique
(droits), écrite avant le code."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update

from app.moderation.models import Contenu
from app.points.models import AnneeAcademique
from app.points.service import aujourd_hui
from app.rapports import export_pdf
from app.referentiel.models import Axe
from tests.conftest import Navigateur
from tests.espace_club import connecter
from tests.test_rapports import RAPPORTS, brouillon, club, complet, soumettre  # noqa: F401
from tests.test_rapports_archive import ARCHIVE, EXPORT, archiviste
from tests.test_rapports_examen import MOTIF, decider, depose, equipe  # noqa: F401

pytestmark = pytest.mark.usefixtures("annuaire")

ENVIRONNEMENT = "sante-environnement"


@pytest.fixture(autouse=True)
def annee(en_base: Callable[..., Any]) -> None:
    """Une seule année académique, commencée il y a 100 jours."""

    async def preparer(db: Any) -> None:
        await db.execute(delete(AnneeAcademique))
        jour = aujourd_hui()
        db.add(AnneeAcademique(libelle="test", debut=jour - timedelta(days=100), fin=jour + timedelta(days=100)))
        await db.commit()

    en_base(preparer)


@pytest.fixture
def autre_axe(en_base: Callable[..., Any]) -> str:
    return en_base(lambda db: db.scalar(select(Axe.code).where(Axe.code != ENVIRONNEMENT).order_by(Axe.ordre)))


def fermer(en_base: Callable[..., Any], code: str) -> None:
    async def ecrire(db: Any) -> None:
        await db.execute(update(Axe).where(Axe.code == code).values(actif=False))
        await db.commit()

    en_base(ecrire)


def carte(navigateur: Navigateur, code: str = ENVIRONNEMENT) -> dict:
    return next(c for c in navigateur.get(RAPPORTS).json()["axes"] if c["code"] == code)


def page(navigateur: Navigateur, code: str = ENVIRONNEMENT) -> Any:
    return navigateur.get(f"{RAPPORTS}/axes/{code}")


def ids(navigateur: Navigateur, code: str = ENVIRONNEMENT) -> set[str]:
    reponse = page(navigateur, code)
    assert reponse.status_code == 200, reponse.text
    return {r["id"] for r in reponse.json()["rapports"]}


# Création ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("qui", ["prof", "presidente"])
def test_un_rapport_cree_depuis_un_axe_le_porte(client: TestClient, club: dict[str, Any], qui: str) -> None:
    auteur = connecter(client, qui)

    reponse = auteur.post(RAPPORTS, json={"modele": "activite", "axe_code": ENVIRONNEMENT})

    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["donnees"]["axe_code"] == ENVIRONNEMENT
    assert reponse.json()["axe"]["code"] == ENVIRONNEMENT


@pytest.mark.parametrize(
    ("modele", "axe"),
    [
        ("activite", "inconnu"),
        ("activite", ""),
        ("activite", "\x00"),
        ("mensuel", ENVIRONNEMENT),
        ("bilan", ENVIRONNEMENT),
    ],
)
def test_un_axe_refuse_ne_cree_aucun_brouillon(
    client: TestClient, club: dict[str, Any], en_base: Callable[..., Any], modele: str, axe: str
) -> None:
    reponse = connecter(client, "prof").post(RAPPORTS, json={"modele": modele, "axe_code": axe})

    assert reponse.status_code == 422
    assert en_base(lambda db: db.scalar(select(func.count()).select_from(Contenu))) == 0


def test_un_axe_ferme_ne_recoit_plus_de_rapport(
    client: TestClient, club: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    prof = connecter(client, "prof")
    en_cours = brouillon(prof, donnees=complet())
    fermer(en_base, ENVIRONNEMENT)

    assert prof.post(RAPPORTS, json={"modele": "activite", "axe_code": ENVIRONNEMENT}).status_code == 422
    assert page(prof).json()["peut_deposer"] is False
    assert carte(prof)["ouvert"] is False
    # Le brouillon qui porte déjà l'axe se soumet encore (spec 038).
    assert soumettre(prof, en_cours).status_code == 200


def test_un_axe_ferme_sans_rapport_visible_disparait(
    client: TestClient, club: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    brouillon(connecter(client, "prof"), donnees=complet())
    fermer(en_base, ENVIRONNEMENT)
    collegue = connecter(client, "collegue")

    assert ENVIRONNEMENT not in {c["code"] for c in collegue.get(RAPPORTS).json()["axes"]}
    assert page(collegue).status_code == 404


@pytest.mark.parametrize("cas", ["eleve", "non_verifie", "suspendu"])
def test_creer_par_axe_garde_les_droits_du_depot(
    client: TestClient,
    club: dict[str, Any],
    creer_eleve: Callable[..., Any],
    creer_encadreur: Callable[..., Any],
    en_base: Callable[..., Any],
    cas: str,
) -> None:
    from app.clubs.models import Club, EtatClub
    from app.encadreurs.models import EtatVerification

    qui = "prof"
    if cas == "eleve":
        qui = creer_eleve("membre", "Yao").identifiant
    elif cas == "non_verifie":
        qui = creer_encadreur("nouveau", etat=EtatVerification.en_attente).identifiant
    else:

        async def suspendre(db: Any) -> None:
            await db.execute(update(Club).where(Club.id == club["club"].id).values(etat=EtatClub.suspendu))
            await db.commit()

        en_base(suspendre)

    reponse = connecter(client, qui).post(RAPPORTS, json={"modele": "activite", "axe_code": ENVIRONNEMENT})

    assert reponse.status_code == 403


@pytest.mark.parametrize("decision", [None, "approuver", "refuser"])
def test_un_rapport_fige_ne_change_pas_daxe(
    client: TestClient, club: dict[str, Any], equipe: Navigateur, autre_axe: str, decision: str | None
) -> None:
    rapport = depose(client, "prof")
    if decision:
        decider(equipe, rapport["id"], decision, **({"motif": MOTIF} if decision == "refuser" else {}))
    prof = connecter(client, "prof")
    version = prof.get(f"{RAPPORTS}/{rapport['id']}").json()["version"]

    reponse = prof.put(f"{RAPPORTS}/{rapport['id']}", json={"version": version, "donnees": complet(axe_code=autre_axe)})

    assert reponse.status_code == 409
    assert ids(prof) == {rapport["id"]}


# Page d'un axe -------------------------------------------------------------------------------------------------


def test_la_page_dun_axe_suit_les_droits_de_lecture(client: TestClient, club: dict[str, Any], autre_axe: str) -> None:
    prof, collegue = connecter(client, "prof"), connecter(client, "collegue")
    presidente, ailleurs = connecter(client, "presidente"), connecter(client, "ailleurs")
    prive = brouillon(prof, donnees=complet())
    depose_ = soumettre(prof, brouillon(prof, donnees=complet(type_activite="sensibilisation"))).json()
    du_meme = soumettre(prof, brouillon(prof, donnees=complet(axe_code=autre_axe))).json()

    assert ids(prof) == {prive["id"], depose_["id"]}
    assert ids(collegue) == ids(presidente) == {depose_["id"]}
    assert ids(ailleurs) == set()
    assert ids(prof, autre_axe) == {du_meme["id"]}
    assert page(prof).json()["peut_deposer"] is True


def test_un_axe_inconnu_est_introuvable(client: TestClient, club: dict[str, Any]) -> None:
    assert page(connecter(client, "prof"), "inconnu").status_code == 404


def test_un_eleve_sans_club_ni_rapport_na_pas_de_page_daxe(
    client: TestClient,
    club: dict[str, Any],
    creer_eleve: Callable[..., Any],
    creer_encadreur: Callable[..., Any],
) -> None:
    creer_eleve("membre", "Yao")

    assert page(connecter(client, "membre")).status_code == 403
    # Un encadreur sans club ni rapport : le même refus, jamais « axe introuvable ».
    creer_encadreur("sans-club")
    assert page(connecter(client, "sans-club")).status_code == 403
    assert client.get(f"{RAPPORTS}/axes/{ENVIRONNEMENT}").status_code == 401


def test_changer_daxe_change_de_page(client: TestClient, club: dict[str, Any], autre_axe: str) -> None:
    prof = connecter(client, "prof")
    rapport = brouillon(prof, donnees=complet())

    prof.put(
        f"{RAPPORTS}/{rapport['id']}", json={"version": rapport["version"], "donnees": complet(axe_code=autre_axe)}
    )

    assert ids(prof) == set()
    assert ids(prof, autre_axe) == {rapport["id"]}


def test_laxe_corrige_ne_vaut_pour_le_club_qua_la_nouvelle_soumission(
    client: TestClient, club: dict[str, Any], equipe: Navigateur, autre_axe: str
) -> None:
    rapport = depose(client, "prof")
    assert decider(equipe, rapport["id"], "corriger", motif=MOTIF).status_code == 200
    prof, collegue = connecter(client, "prof"), connecter(client, "collegue")
    version = prof.get(f"{RAPPORTS}/{rapport['id']}").json()["version"]
    # Une date d'une autre année, non soumise, ne change pas non plus le compteur.
    vieux = (aujourd_hui() - timedelta(days=200)).isoformat()
    corrige = prof.put(
        f"{RAPPORTS}/{rapport['id']}",
        json={"version": version, "donnees": complet(axe_code=autre_axe, date_activite=vieux)},
    ).json()

    assert corrige["axe"]["code"] == autre_axe
    assert collegue.get(f"{RAPPORTS}/{rapport['id']}").json()["axe"]["code"] == ENVIRONNEMENT
    assert (ids(prof), ids(prof, autre_axe)) == (set(), {rapport["id"]})
    assert (ids(collegue), ids(collegue, autre_axe)) == ({rapport["id"]}, set())
    assert carte(prof)["soumis"] == carte(collegue)["soumis"] == 1

    assert soumettre(prof, corrige).status_code == 200
    assert (ids(collegue), ids(collegue, autre_axe)) == (set(), {rapport["id"]})
    assert carte(collegue)["soumis"] == carte(collegue, autre_axe)["soumis"] == 0


# Compteurs -----------------------------------------------------------------------------------------------------


def test_une_carte_par_axe_actif_dans_lordre(
    client: TestClient, club: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    attendu = en_base(lambda db: db.scalars(select(Axe.code).where(Axe.actif).order_by(Axe.ordre))).all()

    cartes = connecter(client, "prof").get(RAPPORTS).json()["axes"]

    assert [c["code"] for c in cartes] == attendu
    assert {(c["soumis"], c["approuves"], c["ouvert"]) for c in cartes} == {(0, 0, True)}


def test_les_compteurs_ne_comptent_que_les_rapports_vivants_du_club(
    client: TestClient, club: dict[str, Any], equipe: Navigateur
) -> None:
    approuve = depose(client, "prof")
    decider(equipe, approuve["id"], "approuver")
    doublon = depose(client, "collegue")
    assert decider(equipe, doublon["id"], "approuver", doublon_de=approuve["id"]).status_code == 200
    refuse = depose(client, "prof", donnees=complet(type_activite="sensibilisation"))
    decider(equipe, refuse["id"], "refuser", motif=MOTIF)
    depose(client, "presidente", donnees=complet(type_activite="sensibilisation"))
    vieux = (aujourd_hui() - timedelta(days=200)).isoformat()
    depose(client, "prof", donnees=complet(date_activite=vieux))
    depose(client, "ailleurs")
    brouillon(connecter(client, "prof"), donnees=complet())

    for qui in ("prof", "presidente"):
        vue = carte(connecter(client, qui))
        assert (vue["soumis"], vue["approuves"]) == (1, 1)


def test_entre_deux_annees_la_derniere_commencee_compte(
    client: TestClient, club: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    depose(client, "prof")
    prof = connecter(client, "prof")

    async def finir(db: Any) -> None:
        await db.execute(update(AnneeAcademique).values(fin=aujourd_hui() - timedelta(days=1)))
        await db.commit()

    async def vider(db: Any) -> None:
        await db.execute(delete(AnneeAcademique))
        await db.commit()

    en_base(finir)
    assert carte(prof)["soumis"] == 1
    en_base(vider)
    assert carte(prof)["soumis"] == 0


def test_un_auteur_dont_le_club_nest_plus_en_service_relit_ses_rapports(
    client: TestClient, club: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    from app.clubs.models import Club, EtatClub

    rapport = depose(client, "prof")

    async def suspendre(db: Any) -> None:
        await db.execute(update(Club).where(Club.id == club["club"].id).values(etat=EtatClub.suspendu))
        await db.commit()

    en_base(suspendre)
    prof = connecter(client, "prof")

    assert ids(prof) == {rapport["id"]}
    assert page(prof).json()["peut_deposer"] is False
    assert carte(prof)["soumis"] is None


# Équipe et PDF -------------------------------------------------------------------------------------------------


def test_larchive_et_son_csv_se_filtrent_par_axe(
    client: TestClient, club: dict[str, Any], creer_collaborateur: Callable[..., Any], autre_axe: str
) -> None:
    rapport = depose(client, "prof")
    depose(client, "prof", donnees=complet(axe_code=autre_axe))
    ailleurs = depose(client, "ailleurs")
    national = archiviste(client, creer_collaborateur, EXPORT, double_auth=True)
    maritime = archiviste(
        client, creer_collaborateur, EXPORT, identifiant="maritime", perimetre_dre="maritime", double_auth=True
    )

    corps = national.get(ARCHIVE, params={"axe": ENVIRONNEMENT}).json()

    libelle = next(a["libelle"] for a in corps["axes"] if a["code"] == ENVIRONNEMENT)
    assert {r["id"] for r in corps["rapports"]} == {rapport["id"], ailleurs["id"]}
    assert {r["axe"] for r in corps["rapports"]} == {libelle}
    assert [r["id"] for r in maritime.get(ARCHIVE, params={"axe": ENVIRONNEMENT}).json()["rapports"]] == [
        ailleurs["id"]
    ]
    lignes = national.get(f"{ARCHIVE}/export.csv", params={"axe": ENVIRONNEMENT}).content.decode("utf-8-sig")
    entete, *reste = lignes.strip().splitlines()
    assert entete.endswith(";Axe")
    assert len(reste) == 2 and all(l.rstrip().rstrip('"').endswith(libelle) for l in reste)
    assert len(maritime.get(f"{ARCHIVE}/export.csv", params={"axe": ENVIRONNEMENT}).text.strip().splitlines()) == 2


def test_le_pdf_porte_laxe(
    client: TestClient, club: dict[str, Any], equipe: Navigateur, monkeypatch: pytest.MonkeyPatch
) -> None:
    rapport = depose(client, "prof")
    decider(equipe, rapport["id"], "approuver")
    textes: list[str] = []
    original = export_pdf._p
    monkeypatch.setattr(export_pdf, "_p", lambda texte, style: textes.append(texte) or original(texte, style))
    prof = connecter(client, "prof")

    assert prof.get(f"{RAPPORTS}/{rapport['id']}/export.pdf").status_code == 200

    libelle = prof.get(f"{RAPPORTS}/{rapport['id']}").json()["axe"]["libelle"]
    assert f"Axe : {libelle}" in textes
