"""Le statut d'un élève (spec 053) : fiche complète à temps, membre d'un club, et ce que chacun ouvre."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.certification import progression
from app.clubs.models import Adhesion, Club, EtatAdhesion, EtatClub
from app.comptes.models import Role, Utilisateur
from app.eleves import statut
from app.eleves.models import Eleve, FicheEleve
from app.jeux import progression as jeux_progression
from app.jeux.models import DefiQuestion, EtoileObtenue
from app.points import classements
from app.points import service as points
from app.points.bareme import BIENVENUE_ELEVE, QUESTION_JOUR_ELEVE
from app.points.models import EtatPlace, PlaceClassement, Semestre
from app.quiz.models import TentativeQuiz
from tests.certification import acquerir, badges, creer_parcours, mettre_a_jour
from tests.conftest import quitter_les_clubs
from tests.fiche import fiche
from tests.quiz import QUIZ, connecter, creer_quiz, gains, jouer, lancer, mauvais_choix

FICHE = "/api/eleves/moi/fiche"


def expirer(en_base: Callable[..., Any], eleve: Utilisateur, jours: int = 1) -> None:
    limite = datetime.now(UTC) - timedelta(days=jours)
    en_base(lambda db: db.execute(update(Eleve).where(Eleve.utilisateur_id == eleve.id).values(fiche_avant_le=limite)))


def mettre_fiche(en_base: Callable[..., Any], eleve: Utilisateur, *, complete: bool) -> None:
    async def inserer(db: AsyncSession) -> None:
        db.add(
            FicheEleve(
                utilisateur_id=eleve.id,
                annee_scolaire="2026-2027",
                complete_le=datetime.now(UTC) if complete else None,
            )
        )

    en_base(inserer)


def adherer(
    en_base: Callable[..., Any],
    eleve: Utilisateur,
    etat: EtatAdhesion = EtatAdhesion.active,
    club: EtatClub = EtatClub.actif,
    echeance: timedelta | None = None,
) -> Club:
    async def inserer(db: AsyncSession) -> Club:
        profil = await db.get(Eleve, eleve.id)
        assert profil is not None
        existant = await db.scalar(select(Club).where(Club.etablissement_id == profil.etablissement_id))
        if existant is None:
            existant = Club(
                etablissement_id=profil.etablissement_id,
                nom="Club de test",
                nom_normalise="club de test",
                etat=club,
                regularisation_jusquau=datetime.now(UTC) + echeance if echeance else None,
                motif_refus="Test" if club is EtatClub.refuse else None,
            )
            db.add(existant)
            await db.flush()
        db.add(
            Adhesion(
                eleve_id=eleve.id,
                club_id=existant.id,
                etat=etat,
                motif_refus="Test" if etat is EtatAdhesion.refusee else None,
            )
        )
        return existant

    return en_base(inserer)


def droits(en_base: Callable[..., Any], eleve: Utilisateur) -> statut.Droits:
    async def lire(db: AsyncSession) -> statut.Droits:
        return await statut.droits(db, await db.get_one(Utilisateur, eleve.id))

    return en_base(lire)


def classes(en_base: Callable[..., Any], **champs: Any) -> list[str]:
    async def lire(db: AsyncSession) -> list[str]:
        resultat = await classements.classement_public(
            db,
            categorie=classements.Categorie.eleves,
            niveau=classements.Niveau.national,
            periode=classements.Periode.historique,
            **champs,
        )
        return [ligne.nom for ligne in resultat.lignes]

    return en_base(lire)


def crediter(en_base: Callable[..., Any], eleve: Utilisateur, action: str, cle: str) -> Any:
    return en_base(lambda db: points.crediter(db, action, eleve.id, cle))


@pytest.fixture
def ama(client: TestClient, creer_eleve: Callable[..., Utilisateur]) -> Utilisateur:
    utilisateur = creer_eleve("ama", "Ama")
    connecter(client, "ama")
    return utilisateur


# Statut -------------------------------------------------------------------------------------------------------


def test_le_delai_par_defaut_est_de_15_jours(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    limite = droits(en_base, ama).fiche_avant_le
    assert limite is not None
    assert timedelta(days=14, hours=23) < limite - datetime.now(UTC) <= timedelta(days=15)


@pytest.mark.parametrize(
    ("depasse", "complete", "restreint"),
    [(False, None, False), (False, False, False), (True, None, True), (True, False, True), (True, True, False)],
)
def test_restreint(
    ama: Utilisateur, en_base: Callable[..., Any], depasse: bool, complete: bool | None, restreint: bool
) -> None:
    if depasse:
        expirer(en_base, ama)
    if complete is not None:
        mettre_fiche(en_base, ama, complete=complete)
    assert droits(en_base, ama).restreint is restreint


@pytest.mark.parametrize(
    ("etat", "club", "membre"),
    [
        (EtatAdhesion.active, EtatClub.en_constitution, True),
        (EtatAdhesion.active, EtatClub.actif, True),
        (EtatAdhesion.active, EtatClub.suspendu, True),
        (EtatAdhesion.active, EtatClub.refuse, False),
        (EtatAdhesion.en_attente_validation, EtatClub.actif, False),
        (EtatAdhesion.en_attente_president, EtatClub.actif, False),
        (EtatAdhesion.refusee, EtatClub.actif, False),
        (EtatAdhesion.retiree, EtatClub.actif, False),
    ],
)
def test_membre(
    ama: Utilisateur, en_base: Callable[..., Any], etat: EtatAdhesion, club: EtatClub, membre: bool
) -> None:
    adherer(en_base, ama, etat, club)
    assert droits(en_base, ama).membre is membre


def test_un_ancien_eleve_et_un_encadreur_ne_sont_pas_concernes(
    ama: Utilisateur, creer_encadreur: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    expirer(en_base, ama)
    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.id == ama.id).values(ancien_eleve_le=datetime.now(UTC))
        )
    )
    assert droits(en_base, ama) == statut.NON_CONCERNE
    assert droits(en_base, creer_encadreur("mentor")) == statut.NON_CONCERNE


# Compte restreint ---------------------------------------------------------------------------------------------


def test_un_eleve_restreint_ne_joue_plus_et_sa_fiche_le_libere(
    client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    adherer(en_base, ama)
    quiz = creer_quiz(en_base)
    partie = lancer(client, quiz)
    expirer(en_base, ama)

    refus = [
        client.post(f"{QUIZ}/{quiz.id}/tentatives"),
        client.get(f"{QUIZ}/tentatives/{partie['tentative_id']}"),
        client.post(
            f"{QUIZ}/tentatives/{partie['tentative_id']}/reponses",
            json={"rang": 1, "choix": mauvais_choix(partie["question"])},
        ),
        client.get(QUIZ),
        client.get("/api/certification"),
        client.post("/api/jeux/quel-axe/parties"),
        client.post(f"/api/jeux/defis/{ama.id}/reponse", json={"choix": 0}),
    ]
    assert [r.status_code for r in refus] == [403] * 7
    assert {r.headers["X-Raison"] for r in refus} == {"fiche-incomplete"}
    assert {r.json()["detail"] for r in refus} == {statut.MESSAGE_FICHE}
    # Il lit toujours son espace et sa fiche, et la complète.
    assert client.get("/api/eleves/moi").status_code == 200
    reponse = client.put(FICHE, json=fiche() | {"version": None})
    assert reponse.status_code == 200, reponse.text
    assert client.get(f"{QUIZ}/tentatives/{partie['tentative_id']}").status_code == 200
    assert client.get("/api/certification").status_code == 200


def test_points_geles_et_classement(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    adherer(en_base, ama)
    assert crediter(en_base, ama, QUESTION_JOUR_ELEVE, "a") is not None
    assert classes(en_base) == ["Ama"]
    expirer(en_base, ama)
    assert crediter(en_base, ama, QUESTION_JOUR_ELEVE, "b") is None
    # Spec 079 : les gains sont gelés, mais Ama garde sa place jusqu'à la décision d'un super-administrateur.
    assert classes(en_base) == ["Ama"]
    mettre_fiche(en_base, ama, complete=True)
    # Même solde qu'avant, et le gain manqué n'est pas rattrapé.
    assert len(gains(en_base, ama.id)) == 1
    assert classes(en_base) == ["Ama"]
    assert crediter(en_base, ama, QUESTION_JOUR_ELEVE, "c") is not None


def test_un_eleve_restreint_ne_prend_pas_un_rang(
    ama: Utilisateur, creer_eleve: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    edem = creer_eleve("edem", "Edem")
    adherer(en_base, ama)
    adherer(en_base, edem)
    for cle in ("1", "2"):
        crediter(en_base, ama, QUESTION_JOUR_ELEVE, cle)
    crediter(en_base, edem, QUESTION_JOUR_ELEVE, "3")

    async def rangs(db: AsyncSession) -> tuple[int | None, int | None]:
        rang = (await classements.classement_personnel(db, await db.get_one(Utilisateur, edem.id))).historique
        return rang.rang_national, rang.rang_club

    assert en_base(rangs) == (2, 2)
    expirer(en_base, ama)
    # Spec 079 : Ama garde son rang national jusqu'à la décision d'un super-administrateur ; le classement interne du
    # club, lui, suit ses membres du moment…
    assert en_base(rangs) == (2, 1)

    # … qui libère sa place : elle ne compte plus tant que sa fiche n'est pas complète.
    en_base(
        lambda db: db.execute(
            update(PlaceClassement).where(PlaceClassement.utilisateur_id == ama.id).values(etat=EtatPlace.liberee)
        )
    )
    assert en_base(rangs) == (1, 1)


# Non membre ---------------------------------------------------------------------------------------------------


def test_un_non_membre_joue_3_quiz_differents(
    client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    quiz = [creer_quiz(en_base, titre=f"Quiz {i}") for i in range(4)]
    assert client.get(QUIZ).json()["quiz_restants"] == 3
    for q in quiz[:3]:
        assert jouer(client, q, 15)["resultat"]["points"] == 0
    assert client.get(QUIZ).json()["quiz_restants"] == 0
    assert client.get("/api/jeux/quiz").json()["restants"] == 0

    refus = client.post(f"{QUIZ}/{quiz[3].id}/tentatives")
    assert (refus.status_code, refus.headers["X-Raison"]) == (403, "limite-quiz")
    # Rejouer un quiz déjà commencé reste possible.
    jouer(client, quiz[0], 15)
    assert gains(en_base, ama.id) == []

    adherer(en_base, ama, club=EtatClub.en_constitution)
    assert client.get(QUIZ).json()["quiz_restants"] is None
    assert jouer(client, quiz[3], 15)["resultat"]["points"] > 0
    # Un quiz réussi sans droit rapporte s'il est réussi de nouveau une fois membre.
    assert jouer(client, quiz[0], 15)["resultat"]["points"] > 0


def test_deux_lancements_simultanes_ne_passent_pas_la_limite(
    client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    quiz = [creer_quiz(en_base, titre=f"Quiz {i}") for i in range(4)]
    for q in quiz[:2]:
        jouer(client, q, 15)
    with ThreadPoolExecutor(2) as fils:
        codes = sorted(r.status_code for r in fils.map(lambda q: client.post(f"{QUIZ}/{q.id}/tentatives"), quiz[2:]))
    assert codes == [201, 403]


def test_un_non_membre_termine_sa_partie_des_jeux(
    client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    adherer(en_base, ama)
    for i in range(3):
        jouer(client, creer_quiz(en_base, titre=f"Quiz {i}"), 15)
    partie = lancer(client, creer_quiz(en_base, titre="Dernier"))
    en_base(lambda db: db.execute(update(Adhesion).values(etat=EtatAdhesion.retiree)))
    assert client.get(f"{QUIZ}/tentatives/{partie['tentative_id']}").status_code == 200


def test_pas_de_certification_sans_club(client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    parcours = creer_parcours(en_base, [1, 2])
    for reponse in (client.get("/api/certification"), client.post(f"{QUIZ}/{parcours[1].id}/tentatives")):
        assert (reponse.status_code, reponse.headers["X-Raison"]) == (403, "non-membre")

    adherer(en_base, ama, club=EtatClub.en_constitution)
    assert client.get("/api/certification").status_code == 200
    partie = lancer(client, parcours[1])
    en_base(lambda db: db.execute(update(Adhesion).values(etat=EtatAdhesion.retiree)))
    adresse = f"{QUIZ}/tentatives/{partie['tentative_id']}"
    assert client.get(adresse).status_code == 403
    assert client.post(f"{adresse}/reponses", json={"rang": 1, "choix": 0}).status_code == 403


def test_pas_de_badge_sans_club(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    acquerir(en_base, ama, creer_parcours(en_base, range(1, 6)), range(1, 6))
    mettre_a_jour(en_base, ama)
    assert badges(en_base, ama.id) == []
    adherer(en_base, ama)
    mettre_a_jour(en_base, ama)
    assert badges(en_base, ama.id) != []


def test_un_non_membre_ne_gagne_que_la_bienvenue(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    assert crediter(en_base, ama, BIENVENUE_ELEVE, "bienvenue") is not None
    assert crediter(en_base, ama, QUESTION_JOUR_ELEVE, "defi") is None
    adherer(en_base, ama, club=EtatClub.suspendu)
    assert crediter(en_base, ama, QUESTION_JOUR_ELEVE, "defi") is not None


def test_pas_d_etoile_sans_droit_de_gagner(client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    quiz = creer_quiz(en_base, niveau="debutant", numero=1)
    jouer(client, quiz, 15)
    assert en_base(lambda db: db.scalar(select(EtoileObtenue.id))) is None
    assert jeux_progression.recompense(ama)
    adherer(en_base, ama)
    jouer(client, quiz, 15)
    assert en_base(lambda db: db.scalar(select(EtoileObtenue.mouvement_id))) is not None


# Classement officiel ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("club", "echeance", "classe"),
    [
        (EtatClub.en_constitution, None, False),
        (EtatClub.actif, None, True),
        (EtatClub.en_regularisation, timedelta(days=3), True),
        (EtatClub.en_regularisation, -timedelta(days=3), False),
        (EtatClub.suspendu, None, False),
    ],
)
def test_seul_un_membre_d_un_club_actif_est_classe(
    ama: Utilisateur, en_base: Callable[..., Any], club: EtatClub, echeance: timedelta | None, classe: bool
) -> None:
    adherer(en_base, ama, club=club, echeance=echeance)
    crediter(en_base, ama, QUESTION_JOUR_ELEVE, "a")
    assert classes(en_base) == (["Ama"] if classe else [])


def test_un_non_membre_n_est_pas_classe(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    crediter(en_base, ama, BIENVENUE_ELEVE, "bienvenue")
    assert classes(en_base) == []


def test_son_club_devenu_actif_l_eleve_entre_avec_tous_ses_points(
    ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    adherer(en_base, ama, club=EtatClub.en_constitution)
    crediter(en_base, ama, BIENVENUE_ELEVE, "bienvenue")
    assert classes(en_base) == []
    en_base(lambda db: db.execute(update(Club).values(etat=EtatClub.actif)))
    assert classes(en_base) == ["Ama"]


def test_les_autres_comptes_gardent_leurs_regles(
    client: TestClient,
    creer_encadreur: Callable[..., Utilisateur],
    creer_utilisateur: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    quiz = [creer_quiz(en_base, titre=f"Quiz {i}") for i in range(4)]
    creer_utilisateur("vis", Role.visiteur, email="vis@test.tg", email_confirme_le=datetime.now(UTC))
    creer_encadreur("mentor")
    for identifiant in ("vis", "mentor"):
        connecter(client, identifiant)
        for q in quiz:
            jouer(client, q, 15)
        assert client.get(QUIZ).json()["quiz_restants"] is None


@pytest.mark.parametrize("cas", ["restreint", "sans_club", "club_en_constitution"])
def test_le_gel_et_le_semestre_suivent_la_meme_regle(ama: Utilisateur, en_base: Callable[..., Any], cas: str) -> None:
    aujourd_hui = points.aujourd_hui()

    async def ouvrir(db: AsyncSession) -> Semestre:
        ligne = Semestre(libelle="S", debut=aujourd_hui - timedelta(days=9), fin=aujourd_hui + timedelta(days=9))
        db.add(ligne)
        return ligne

    semestre = en_base(ouvrir)
    club = adherer(en_base, ama)
    crediter(en_base, ama, QUESTION_JOUR_ELEVE, "a")

    def figes() -> list[str]:
        lignes = en_base(lambda db: classements.classement_a_figer(db, semestre, limite=50))
        return [ligne.pseudonyme for ligne in lignes]

    assert figes() == ["Ama"]
    if cas == "restreint":
        expirer(en_base, ama)
    elif cas == "sans_club":
        en_base(lambda db: quitter_les_clubs(db, ama.id))
    else:
        etat = EtatClub.en_constitution
        en_base(lambda db: db.execute(update(Club).where(Club.id == club.id).values(etat=etat)))
    # Spec 079 : Ama garde sa place, au gel comme au semestre, jusqu'à la décision d'un super-administrateur…
    assert figes() == ["Ama"]
    assert en_base(lambda db: _carte(db, ama.id)).classe is True
    # … qui la libère : elle sort des deux à la fois.
    en_base(
        lambda db: db.execute(
            update(PlaceClassement).where(PlaceClassement.utilisateur_id == ama.id).values(etat=EtatPlace.liberee)
        )
    )
    assert figes() == []
    carte = en_base(lambda db: _carte(db, ama.id))
    assert carte.classe is False


async def _carte(db: AsyncSession, eleve_id: Any) -> Any:
    return (await classements.classement_personnel(db, await db.get_one(Utilisateur, eleve_id))).semestre


def test_les_acquis_restent_lisibles_sans_acces_au_parcours(
    client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    quiz = creer_parcours(en_base)
    adherer(en_base, ama)
    acquerir(en_base, ama, quiz, range(1, 21))
    mettre_a_jour(en_base, ama)
    en_base(lambda db: quitter_les_clubs(db, ama.id))

    assert client.get("/api/certification").status_code == 403
    acquis = client.get("/api/certification/acquis").json()
    assert len(acquis["badges"]) == 5 and acquis["certificat"]["numero"]
    assert client.put("/api/certification/club", json={"afficher": True}).status_code == 200
    expirer(en_base, ama)
    assert client.get("/api/certification/acquis").json()["certificat"]["afficher_club"] is True


def test_une_place_ne_souvre_pas_sans_droit(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    quiz = creer_parcours(en_base, places=[1])

    async def reussir(db: AsyncSession) -> Any:
        joueur = await db.get_one(Utilisateur, ama.id)
        tentative = TentativeQuiz(joueur_id=ama.id, quiz_id=quiz[1].id)
        return await progression.enregistrer_reussite(db, joueur, quiz[1], tentative)

    assert en_base(reussir) is None
    assert en_base(lambda db: progression.places_reussies(db, ama.id)) == set()


def test_le_site_sait_quand_rien_ne_se_gagne(client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    en_base(_defi)
    quiz = creer_quiz(en_base)
    assert jouer(client, quiz, justes=15)["resultat"]["sans_club"] is True
    assert client.get("/api/jeux/defi-du-jour").json()["points_possibles"] is False
    adherer(en_base, ama)
    resultat = jouer(client, quiz, justes=15)["resultat"]
    assert resultat["sans_club"] is False and resultat["points"] > 0
    assert client.get("/api/jeux/defi-du-jour").json()["points_possibles"] is True


async def _defi(db: AsyncSession) -> None:
    db.add(
        DefiQuestion(
            ordre=1, categorie="Hygiène", question="Que faire ?", options=["A", "B"], bonne_reponse=1,
            explication="Parce que.", actif=True,
        )
    )  # fmt: skip


# Migration ----------------------------------------------------------------------------------------------------


def test_la_migration_donne_15_jours_et_clot_les_passations(
    ama: Utilisateur, en_base: Callable[..., Any], creer_club: Callable[..., Club]
) -> None:
    from pathlib import Path

    from alembic.config import Config

    from alembic import command

    club = creer_club(ama)
    configuration = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    command.downgrade(configuration, "48e09ccc828b")
    try:
        en_base(
            lambda db: db.execute(
                text(
                    "INSERT INTO club_passation (id, club_id, successeur_id, propose_par, etat) "
                    "VALUES (uuidv7(), :club, :eleve, :eleve, 'en_attente_encadreur'), "
                    "(uuidv7(), :club, :eleve, :eleve, 'validee')"
                ),
                {"club": club.id, "eleve": ama.id},
            )
        )
        en_base(lambda db: db.execute(text("UPDATE utilisateur SET cree_le = now() - interval '90 days'")))
    finally:
        command.upgrade(configuration, "head")
    (etat, motif), decidee = en_base(
        lambda db: db.execute(text("SELECT etat, motif_refus FROM club_passation ORDER BY etat"))
    ).all()
    assert tuple(decidee) == ("validee", None)
    assert etat == "refusee" and "encadreurs" in motif
    # Un compte ancien a 15 jours à partir de la migration, pas de son inscription.
    assert not droits(en_base, ama).restreint
