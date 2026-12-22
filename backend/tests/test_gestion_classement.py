"""Module « Classement » (spec 079, lot 3) : super-administrateur seulement. Partie critique : points, droits et
classements (docs/TESTING.md)."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from app.admin.models import JournalAudit
from app.comptes.models import StatutCompte, Utilisateur
from app.points.models import EtatPlace, MouvementPoints, PlaceClassement, Semestre
from app.validations.models import DemandeValidation, EtatDemande, TypeDemande
from tests.conftest import Navigateur, connecter_admin, quitter_les_clubs
from tests.test_classements import point, semestre  # noqa: F401
from tests.test_places_classement import retenir, suspendre, synchroniser

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres("actif")]

CLASSEMENT = "/api/admin/classement"
PUBLIC = "/api/classements"
MOTIF = "Demande écrite du parent du 3 décembre."


def chef(client: TestClient, creer_collaborateur: Callable[..., Any], identifiant: str = "chef") -> Navigateur:
    creer_collaborateur(identifiant, super_admin=True, double_auth=True)
    navigateur = Navigateur(client)
    connecter_admin(navigateur, identifiant)  # type: ignore[arg-type]
    return navigateur


def lignes(navigateur: Navigateur, **params: Any) -> list[dict[str, Any]]:
    reponse = navigateur.get(CLASSEMENT, params=params)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()["lignes"]


def noms(navigateur: Navigateur, **params: Any) -> list[str]:
    return [ligne["pseudonyme"] or ligne["nom"] for ligne in lignes(navigateur, **params)]


def geste(navigateur: Navigateur, nom: str, utilisateur_id: UUID, motif: str = MOTIF) -> Any:
    return navigateur.post(
        f"{CLASSEMENT}/gestes", json={"geste": nom, "utilisateur_id": str(utilisateur_id), "motif": motif}
    )


def publics(client: TestClient) -> list[str]:
    return [ligne["nom"] for ligne in client.get(PUBLIC).json()["lignes"]]


@pytest.fixture
def eleves(
    creer_eleve: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
    semestre: Semestre,  # noqa: F811
) -> dict[str, Utilisateur]:
    """Trois élèves classés : Ama (Grand Lomé, 100), Kofi (Grand Lomé, 60), Yao (Kara, 30)."""
    personnes = {
        "ama": creer_eleve("ama", "Ama", dre="grand-lome", prenom="Ama", nom="Mensah"),
        "kofi": creer_eleve("kofi", "Kofi", dre="grand-lome", prenom="Kofi", nom="Agbo"),
        "yao": creer_eleve("yao", "Yao", dre="kara", prenom="Yao", nom="Têtè"),
    }
    for (nom, eleve), montant in zip(personnes.items(), (100, 60, 30), strict=True):
        point(en_base, eleve.id, montant, nom, semestre_id=semestre.id)
    retenir(en_base, *(e.id for e in personnes.values()))
    return personnes


def test_seul_un_super_administrateur_ouvre_le_module(
    client: TestClient, eleves: dict[str, Utilisateur], creer_collaborateur: Callable[..., Any]
) -> None:
    tous = {(m, a) for m in ("points", "tableau_de_bord") for a in ("consulter", "modifier", "approuver")}
    creer_collaborateur("national", droits=tous, double_auth=True)
    navigateur = Navigateur(client)
    connecter_admin(navigateur, "national")  # type: ignore[arg-type]

    for reponse in (
        navigateur.get(CLASSEMENT),
        navigateur.get(f"{CLASSEMENT}/a-valider"),
        navigateur.get(f"{CLASSEMENT}/decisions"),
        navigateur.get(f"{CLASSEMENT}/resume"),
        geste(navigateur, "sortir", eleves["ama"].id),
    ):
        assert reponse.status_code == 403, reponse.text


def test_aucune_route_d_ecriture_des_points_ne_s_ouvre_a_un_collaborateur(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    """Spec 079 : même avec tous les droits « Points et classements », seul un super-administrateur écrit. Les routes se
    lisent dans l'application : une nouvelle route d'écriture oubliée échoue ici."""
    from uuid import uuid4

    from app.main import app

    tous = {(m, a) for m in ("points", "tableau_de_bord") for a in ("consulter", "modifier", "approuver")}
    creer_collaborateur("national", droits=tous, double_auth=True)
    navigateur = Navigateur(client)
    connecter_admin(navigateur, "national")  # type: ignore[arg-type]
    ecritures = [
        (methode.upper(), chemin)
        for chemin, operations in app.openapi()["paths"].items()
        if chemin.startswith(("/api/admin/points", CLASSEMENT))
        for methode in operations
        if methode in ("post", "put", "patch", "delete")
    ]
    assert len(ecritures) >= 15

    for methode, chemin in ecritures:
        url = chemin
        for parametre in ("semestre_id", "utilisateur_id", "annee_id", "eleve_id", "ligne_id"):
            url = url.replace(f"{{{parametre}}}", str(uuid4()))
        url = url.replace("{code}", "eleve.bienvenue")
        reponse = navigateur.request(methode, url, json={})
        assert reponse.status_code == 403, (methode, chemin, reponse.text)


def test_la_liste_et_ses_filtres(
    client: TestClient, eleves: dict[str, Utilisateur], creer_collaborateur: Callable[..., Any]
) -> None:
    navigateur = chef(client, creer_collaborateur)

    tout = lignes(navigateur)
    assert [(ligne["pseudonyme"], ligne["rang"], ligne["points"], ligne["etat"]) for ligne in tout] == [
        ("Ama", 1, 100, "classe"),
        ("Kofi", 2, 60, "classe"),
        ("Yao", 3, 30, "classe"),
    ]
    assert (tout[0]["prenom"], tout[0]["nom"], tout[0]["identifiant"]) == ("Ama", "Mensah", "ama")
    # Seul et combiné, sans accents, et l'ordre inversé.
    assert noms(navigateur, dre="kara") == ["Yao"]
    assert noms(navigateur, dre=["kara", "grand-lome"], points_min=50) == ["Ama", "Kofi"]
    assert noms(navigateur, recherche="tete") == ["Yao"]
    assert noms(navigateur, recherche="mensah", dre="kara") == []
    assert noms(navigateur, rang_min=2, rang_max=2) == ["Kofi"]
    assert noms(navigateur, points_max=60, tri="points", inverse=True) == ["Yao", "Kofi"]
    assert noms(navigateur, tri="nom") == ["Ama", "Kofi", "Yao"]
    assert noms(navigateur, club=tout[2]["club_id"]) == ["Yao"]
    assert noms(navigateur, club=tout[0]["club_id"]) == ["Ama", "Kofi"]
    assert noms(navigateur, etat="sorti") == []
    # Au-delà de la dernière page : rien, mais le total reste juste.
    au_dela = navigateur.get(CLASSEMENT, params={"page": 9}).json()
    assert (au_dela["lignes"], au_dela["total"]) == ([], 3)
    assert navigateur.get(CLASSEMENT).json()["total"] == 3


def test_une_sortie_a_valider_se_voit_et_se_valide(
    client: TestClient,
    eleves: dict[str, Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    navigateur = chef(client, creer_collaborateur)
    suspendre(en_base, eleves["kofi"].id, StatutCompte.suspendu)
    assert synchroniser(en_base, eleves["kofi"].id) == 1

    (kofi,) = lignes(navigateur, etat="a_valider")
    assert (kofi["pseudonyme"], kofi["cause"], kofi["rang"]) == ("Kofi", "compte_suspendu", 2)
    assert noms(navigateur, cause="compte_suspendu") == ["Kofi"]
    assert navigateur.get(f"{CLASSEMENT}/resume").json()["a_valider"] == 1
    moi = navigateur.get("/api/admin/moi").json()
    assert (moi["classement_a_valider"], moi["demandes_a_decider"]) == (1, 0)

    (demande,) = navigateur.get(f"{CLASSEMENT}/a-valider").json()["elements"]
    assert demande["effet"] == {"rang_avant": 2, "points_avant": 60.0, "rang_apres": None, "points_apres": 60.0}
    # Refuser sans motif n'est pas possible : le motif va au journal.
    corps = {"demandes": [{"id": demande["id"], "version": demande["version"]}], "valider": False}
    assert navigateur.post(f"{CLASSEMENT}/a-valider/decision", json=corps).status_code == 422

    reponse = navigateur.post(f"{CLASSEMENT}/a-valider/decision", json=corps | {"valider": True, "motif": MOTIF})

    assert reponse.json() == {"traitees": 1, "erreurs": []}
    assert "Kofi" not in publics(client)
    assert lignes(navigateur, recherche="kofi")[0]["etat"] == "sorti"
    # Une seconde décision sur la même demande est refusée, sans bloquer le lot.
    bilan = navigateur.post(f"{CLASSEMENT}/a-valider/decision", json=corps | {"valider": True}).json()
    assert bilan["traitees"] == 0
    assert "déjà été traitée" in bilan["erreurs"][0]["message"]
    (decision,) = navigateur.get(f"{CLASSEMENT}/decisions").json()["elements"]
    assert (decision["action"], decision["concerne_prenom"], decision["details"]["motif"]) == (
        "demande_validee",
        "Kofi",
        MOTIF,
    )


def test_une_baisse_montre_son_effet(
    client: TestClient,
    eleves: dict[str, Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    navigateur = chef(client, creer_collaborateur)
    ligne = en_base(
        lambda db: db.scalar(select(MouvementPoints).where(MouvementPoints.utilisateur_id == eleves["ama"].id))
    )

    async def demander(db: Any) -> None:
        db.add(
            DemandeValidation(
                type=TypeDemande.baisse_points, utilisateur_id=eleves["ama"].id, mouvement_id=ligne.id,
                cause="partage_retire", par="equipe",
            )
        )  # fmt: skip

    en_base(demander)

    (demande,) = navigateur.get(f"{CLASSEMENT}/a-valider", params={"type": "baisse_points"}).json()["elements"]

    assert (demande["montant"], demande["pseudonyme"]) == (100, "Ama")
    assert demande["effet"] == {"rang_avant": 1, "points_avant": 100.0, "rang_apres": None, "points_apres": 0.0}
    # Rien ne baisse avant la décision ; validée deux fois en même temps, la baisse ne s'écrit qu'une fois.
    assert lignes(navigateur, recherche="ama")[0]["points"] == 100
    corps = {"demandes": [{"id": demande["id"], "version": demande["version"]}], "valider": True, "motif": MOTIF}
    with ThreadPoolExecutor(2) as fils:
        bilans = list(
            fils.map(lambda _: navigateur.post(f"{CLASSEMENT}/a-valider/decision", json=corps).json(), range(2))
        )
    assert sorted(b["traitees"] for b in bilans) == [0, 1]
    somme = select(func.sum(MouvementPoints.montant)).where(MouvementPoints.utilisateur_id == eleves["ama"].id)
    assert en_base(lambda db: db.scalar(somme)) == 0
    assert "Ama" not in publics(client)


def test_deux_baisses_pour_la_meme_personne_ont_chacune_leur_effet(
    client: TestClient,
    eleves: dict[str, Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    semestre: Semestre,  # noqa: F811
) -> None:
    navigateur = chef(client, creer_collaborateur)
    # Ama : 100 + 50 = 150 ; Kofi 60 ; Yao 30.
    second = point(en_base, eleves["ama"].id, 50, "ama-bonus", semestre_id=semestre.id)
    premier = en_base(
        lambda db: db.scalar(
            select(MouvementPoints).where(
                MouvementPoints.utilisateur_id == eleves["ama"].id, MouvementPoints.montant == 100
            )
        )
    )

    async def demander(db: Any) -> None:
        for ligne in (premier, second):
            db.add(
                DemandeValidation(
                    type=TypeDemande.baisse_points, utilisateur_id=eleves["ama"].id, mouvement_id=ligne.id,
                    cause="partage_retire", par="equipe",
                )
            )  # fmt: skip

    en_base(demander)

    elements = navigateur.get(f"{CLASSEMENT}/a-valider", params={"type": "baisse_points"}).json()["elements"]
    effets = {e["montant"]: e["effet"] for e in elements}
    # Chacune seule : -100 la fait passer derrière Kofi ; -50 la laisse première.
    assert effets == {
        100: {"rang_avant": 1, "points_avant": 150.0, "rang_apres": 2, "points_apres": 50.0},
        50: {"rang_avant": 1, "points_avant": 150.0, "rang_apres": 1, "points_apres": 100.0},
    }


def test_masquer_puis_reafficher(
    client: TestClient,
    eleves: dict[str, Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    navigateur = chef(client, creer_collaborateur)

    assert geste(navigateur, "masquer", eleves["ama"].id, "Co").status_code == 422
    assert geste(navigateur, "masquer", eleves["ama"].id).status_code == 204

    assert "Ama" not in publics(client)
    # Le module la montre toujours, à son rang ; un second masquage est refusé.
    (ama,) = lignes(navigateur, etat="masque")
    assert (ama["pseudonyme"], ama["rang"], ama["masque"]) == ("Ama", 1, True)
    assert geste(navigateur, "masquer", eleves["ama"].id).status_code == 409
    assert geste(navigateur, "reafficher", eleves["ama"].id).status_code == 204
    assert publics(client)[0] == "Ama"
    actions = en_base(
        lambda db: db.scalars(select(JournalAudit.action).where(JournalAudit.cible_id == str(eleves["ama"].id)))
    )
    assert {"classements_masques", "classements_montres"} <= set(actions.all())


def test_sortir_puis_remettre(
    client: TestClient,
    eleves: dict[str, Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    navigateur = chef(client, creer_collaborateur)

    assert geste(navigateur, "sortir", eleves["kofi"].id).status_code == 204

    assert "Kofi" not in publics(client)
    place = en_base(
        lambda db: db.scalar(select(PlaceClassement).where(PlaceClassement.utilisateur_id == eleves["kofi"].id))
    )
    assert (place.etat, place.motif) == (EtatPlace.exclue, MOTIF)
    # Sorti par décision, sans autre cause : il ne revient pas seul.
    synchroniser(en_base, eleves["kofi"].id)
    assert "Kofi" not in publics(client)
    assert geste(navigateur, "sortir", eleves["kofi"].id).status_code == 409

    assert geste(navigateur, "remettre", eleves["kofi"].id).status_code == 204
    assert "Kofi" in publics(client)
    assert lignes(navigateur, recherche="kofi")[0]["etat"] == "classe"


def test_remettre_une_personne_sans_club_la_maintient(
    client: TestClient,
    eleves: dict[str, Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    navigateur = chef(client, creer_collaborateur)
    en_base(lambda db: quitter_les_clubs(db, eleves["yao"].id))
    synchroniser(en_base, eleves["yao"].id)
    # Le geste « sortir » tranche la sortie à valider.
    assert geste(navigateur, "sortir", eleves["yao"].id).status_code == 204
    sortie = en_base(
        lambda db: db.scalar(select(DemandeValidation).where(DemandeValidation.utilisateur_id == eleves["yao"].id))
    )
    assert sortie.etat is EtatDemande.validee

    assert geste(navigateur, "remettre", eleves["yao"].id).status_code == 204

    (yao,) = lignes(navigateur, recherche="yao")
    assert (yao["etat"], yao["cause"]) == ("maintenu", "sans_affiliation")
    # Maintenu pour cette cause : elle ne rouvre pas de sortie.
    assert synchroniser(en_base, eleves["yao"].id) == 0
    assert "Yao" in publics(client)


def test_la_pastille_alerte_sur_la_verification_et_les_demandes_anciennes(
    client: TestClient,
    eleves: dict[str, Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    navigateur = chef(client, creer_collaborateur)
    assert navigateur.get(f"{CLASSEMENT}/resume").json()["verification_en_retard"] is True
    suspendre(en_base, eleves["kofi"].id, StatutCompte.suspendu)
    synchroniser(en_base, eleves["kofi"].id)
    il_y_a_8_jours = datetime.now(UTC) - timedelta(days=8)
    en_base(lambda db: db.execute(update(DemandeValidation).values(cree_le=il_y_a_8_jours)))

    from app.points import places

    en_base(places.verifier_tout)

    resume = navigateur.get(f"{CLASSEMENT}/resume").json()
    assert (resume["a_valider"], resume["en_retard"], resume["verification_en_retard"]) == (1, 1, False)
    # Kofi est un élève : sa sortie à valider est signalée avant le gel d'un semestre.
    assert resume["sorties_eleves"] == 1


def test_les_dates_de_decision_et_le_nom_des_filtres(
    client: TestClient, eleves: dict[str, Utilisateur], creer_collaborateur: Callable[..., Any]
) -> None:
    navigateur = chef(client, creer_collaborateur)
    assert geste(navigateur, "sortir", eleves["kofi"].id).status_code == 204
    aujourd_hui = datetime.now(UTC).date()

    # Les dates bornent la dernière décision sur la place : une place jamais décidée n'y entre pas.
    assert noms(navigateur, du=aujourd_hui.isoformat()) == ["Kofi"]
    assert noms(navigateur, au=(aujourd_hui - timedelta(days=1)).isoformat()) == []
    assert noms(navigateur, etat=["classe", "sorti"], du=aujourd_hui.isoformat()) == ["Kofi"]
    inversees = navigateur.get(CLASSEMENT, params={"du": aujourd_hui.isoformat(), "au": "2020-01-01"})
    assert inversees.status_code == 422

    # Le nom du club filtré revient même quand aucune ligne ne s'affiche.
    yao = lignes(navigateur, recherche="yao")[0]
    vide = navigateur.get(CLASSEMENT, params={"club": yao["club_id"], "etat": "sorti"}).json()
    assert vide["lignes"] == []
    assert vide["noms"] == {yao["club_id"]: yao["club"]}
