"""Présidence et bureau du club (specs 053 et 072) : décidés par un encadrant du club, ou par l'équipe s'il n'y en a
pas. Le bureau compte le président et 20 postes, aux intitulés accordés au sexe de l'élève."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid7

import pytest
from sqlalchemy import select, update

from app.admin.models import JournalAudit
from app.clubs.models import Club, ClubPassation, EtatClub, EtatPassation, PosteBureau, Rattachement
from app.comptes.models import Sexe, Utilisateur
from app.eleves.models import Eleve, FicheEleve
from app.moderation.models import Contenu
from app.notifications.models import Notification
from tests.conftest import etablissement_de
from tests.espace_club import ACTUALITES, adherer, champs_actualite, connecter, rattacher, scene

MON_CLUB = "/api/clubs/mon-club-sante"


@pytest.fixture
def s(
    client: Any, creer_eleve: Any, creer_club: Any, creer_encadreur: Any, creer_collaborateur: Any, en_base: Any
) -> dict[str, Any]:
    """Un club actif : Zoé (présidente), Ama et Kofi (membres), un encadrant."""
    resultat = scene(client, creer_eleve, creer_club, creer_encadreur, creer_collaborateur, en_base)
    kofi = creer_eleve("kofi", "Kofi", etablissement_id=resultat["club"].etablissement_id, prenom="Kofi", nom="Zinsou")
    return resultat | {
        "kofi": kofi,
        "a_kofi": adherer(en_base, kofi, resultat["club"]).id,
        "a_ama": en_base(lambda db: _adhesion(db, resultat["membre"])),
        "a_zoe": en_base(lambda db: _adhesion(db, resultat["president"])),
    }


async def _adhesion(db: Any, eleve: Utilisateur) -> Any:
    from app.clubs.models import Adhesion

    return await db.scalar(select(Adhesion.id).where(Adhesion.eleve_id == eleve.id))


def president(s: dict[str, Any], affiliation: Any, nav: str = "nav_encadreur") -> Any:
    return s[nav].put(f"{MON_CLUB}/president", json={"affiliation_id": str(affiliation)})


def poste(s: dict[str, Any], code: str, affiliation: Any, nav: str = "nav_encadreur") -> Any:
    return s[nav].put(f"{MON_CLUB}/bureau/{code}", json={"affiliation_id": str(affiliation)})


def president_id(en_base: Callable[..., Any], s: dict[str, Any]) -> Any:
    return en_base(lambda db: db.scalar(select(Club.president_id).where(Club.id == s["club"].id)))


def sans_encadreur(en_base: Callable[..., Any]) -> None:
    en_base(lambda db: db.execute(update(Rattachement).values(etat="retire")))


# Présidence -----------------------------------------------------------------------------------------------------


def test_lencadreur_designe_le_president_aussitot(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    contenu = s["nav_president"].post(ACTUALITES, json=champs_actualite()).json()["id"]

    reponse = president(s, s["a_ama"])

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["president_pseudonyme"] == "Ama du Golfe"
    # Spec 071 : l'encadrant reconnaît le président par son nom officiel.
    assert (reponse.json()["president_prenom"], reponse.json()["president_nom"]) == ("Ama", "Mensah")
    assert president_id(en_base, s) == s["membre"].id
    # L'ancienne présidente perd la gestion, la nouvelle l'a ; les contenus du club suivent.
    assert s["nav_president"].post(ACTUALITES, json=champs_actualite()).status_code == 403
    assert s["nav_membre"].post(ACTUALITES, json=champs_actualite()).status_code == 201
    auteur = en_base(lambda db: db.scalar(select(Contenu.auteur_id).where(Contenu.id == contenu)))
    assert auteur == s["membre"].id
    # L'historique, le journal et les deux élèves prévenus.
    passation = en_base(lambda db: db.scalar(select(ClubPassation)))
    assert (passation.etat, passation.successeur_id) == (EtatPassation.validee, s["membre"].id)
    journal = en_base(lambda db: db.scalar(select(JournalAudit).where(JournalAudit.action == "club_passation")))
    assert journal.auteur_id == s["encadreur"].id
    assert (journal.details["avant"], journal.details["par"]) == (str(s["president"].id), "encadreur")
    prevenus = en_base(
        lambda db: db.scalars(select(Notification.utilisateur_id).where(Notification.type == "club_president"))
    ).all()
    assert set(prevenus) == {s["president"].id, s["membre"].id}


def test_un_premier_president_exige_un_club_en_service(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    en_base(lambda db: db.execute(update(Club).values(president_id=None, etat=EtatClub.en_constitution)))
    assert president(s, s["a_ama"]).status_code == 409
    en_base(lambda db: db.execute(update(Club).values(etat=EtatClub.actif)))
    assert president(s, s["a_ama"]).status_code == 200


@pytest.mark.parametrize("cible", ["president", "poste"])
def test_le_choix_doit_etre_un_membre_actif_et_a_jour(
    s: dict[str, Any], en_base: Callable[..., Any], creer_eleve: Callable[..., Utilisateur], cible: str
) -> None:
    def choisir(affiliation: Any) -> int:
        reponse = president(s, affiliation) if cible == "president" else poste(s, "tresorier_general", affiliation)
        return reponse.status_code

    assert choisir(uuid7()) == 404
    attente = creer_eleve("attente", "Attente", etablissement_id=s["club"].etablissement_id)
    assert choisir(adherer(en_base, attente, s["club"], "en_attente_validation").id) == 409

    en_base(lambda db: db.execute(update(Utilisateur).where(Utilisateur.id == s["kofi"].id).values(statut="suspendu")))
    assert choisir(s["a_kofi"]) == 409

    hier = datetime.now(UTC) - timedelta(days=1)
    en_base(
        lambda db: db.execute(update(Eleve).where(Eleve.utilisateur_id == s["membre"].id).values(fiche_avant_le=hier))
    )
    reponse = president(s, s["a_ama"]) if cible == "president" else poste(s, "tresorier_general", s["a_ama"])
    assert reponse.status_code == 409 and "fiche" in reponse.json()["detail"]


def test_redesigner_la_presidente_en_place_est_refuse(s: dict[str, Any]) -> None:
    assert president(s, s["a_zoe"]).status_code == 409


def test_seul_un_encadreur_du_club_decide(
    s: dict[str, Any], client: Any, en_base: Callable[..., Any], creer_encadreur: Callable[..., Utilisateur]
) -> None:
    ailleurs = creer_encadreur("prof.kara", dre="kara")
    lieu = etablissement_de(en_base, "kara")

    async def autre_club(db: Any) -> Club:
        from app.clubs import activation

        return await activation.club_de(db, lieu)

    rattacher(en_base, ailleurs, en_base(autre_club))
    s["nav_ailleurs"] = connecter(client, "prof.kara")
    for nav, code in (("nav_ailleurs", 404), ("nav_president", 403), ("nav_membre", 403)):
        assert president(s, s["a_ama"], nav).status_code == code
        assert poste(s, "tresorier_general", s["a_ama"], nav).status_code == code
    assert s["nav_president"].delete(f"{MON_CLUB}/bureau/tresorier_general").status_code == 403
    # L'encadreur d'un autre club ne touche que le bureau du sien : le poste d'ici reste attribué.
    assert poste(s, "tresorier_general", s["a_ama"]).status_code == 200
    assert s["nav_ailleurs"].delete(f"{MON_CLUB}/bureau/tresorier_general").status_code == 409
    assert [p["poste"] for p in s["nav_encadreur"].get(MON_CLUB).json()["bureau"]] == ["tresorier_general"]
    assert president_id(en_base, s) == s["president"].id


@pytest.mark.parametrize(
    "route",
    ["/api/clubs/moi/passation", "/api/clubs/moi/passation/annuler", "/api/admin/clubs/passations/x/valider"],
)
def test_lancien_circuit_nexiste_plus(s: dict[str, Any], route: str) -> None:
    assert s["nav_president"].post(route, json={}).status_code in (404, 405)


def test_le_president_ne_se_retire_pas_et_ne_demenage_pas(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    version = s["nav_president"].get("/api/eleves/moi").json()["version"]
    ailleurs = str(etablissement_de(en_base, "kara"))
    corps = {"version": version, "etablissement_id": ailleurs}
    assert s["nav_president"].patch("/api/eleves/moi", json=corps).status_code == 409
    assert president(s, s["a_ama"]).status_code == 200
    assert s["nav_president"].patch("/api/eleves/moi", json=corps).status_code == 200


# Équipe, en secours -----------------------------------------------------------------------------------------------


def test_lequipe_designe_seulement_sans_encadreur_actif(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    adresse = f"/api/admin/clubs/{s['club'].id}"
    corps = {"affiliation_id": str(s["a_ama"])}
    assert s["admin"].get(f"{adresse}/suivi").json()["sans_encadreur"] is False
    assert s["admin"].put(f"{adresse}/president", json=corps).status_code == 409

    sans_encadreur(en_base)
    assert s["admin"].get(f"{adresse}/suivi").json()["sans_encadreur"] is True
    assert s["admin"].put(f"{adresse}/president", json=corps).status_code == 200
    assert president_id(en_base, s) == s["membre"].id


def test_lequipe_reste_dans_sa_dre_et_dans_ses_droits(
    s: dict[str, Any], client: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any]
) -> None:
    from tests.espace_club import moderateur

    sans_encadreur(en_base)
    adresse = f"/api/admin/clubs/{s['club'].id}/president"
    corps = {"affiliation_id": str(s["a_ama"])}
    kara = moderateur(client, creer_collaborateur, "kara", perimetre_dre="kara")
    assert kara.put(adresse, json=corps).status_code == 404
    assert s["nav_encadreur"].put(adresse, json=corps).status_code == 403
    assert president_id(en_base, s) == s["president"].id


# Bureau -----------------------------------------------------------------------------------------------------------


def test_un_poste_sattribue_se_remplace_et_se_retire(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    reponse = poste(s, "tresorier_general", s["a_ama"])
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["bureau"] == [
        {
            "poste": "tresorier_general",
            "intitule": "Trésorier/e général/e",
            "pseudonyme": "Ama du Golfe",
            "prenom": "Ama",
            "nom": "Mensah",
            "affiliation_id": str(s["a_ama"]),
        }
    ]
    assert [p["pseudonyme"] for p in poste(s, "tresorier_general", s["a_kofi"]).json()["bureau"]] == ["Kofi"]
    # Ama, remplacée, peut prendre un autre poste ; l'ordre est celui du bureau.
    bureau = poste(s, "vice_president", s["a_ama"]).json()["bureau"]
    assert [p["poste"] for p in bureau] == ["vice_president", "tresorier_general"]

    retrait = s["nav_encadreur"].delete(f"{MON_CLUB}/bureau/tresorier_general")
    assert [p["poste"] for p in retrait.json()["bureau"]] == ["vice_president"]
    assert s["nav_encadreur"].delete(f"{MON_CLUB}/bureau/tresorier_general").status_code == 409
    # L'historique reste, et chaque décision est journalisée.
    assert len(en_base(lambda db: db.scalars(select(PosteBureau))).all()) == 3
    actions = en_base(
        lambda db: db.scalars(select(JournalAudit.action).where(JournalAudit.action.like("club_poste%")))
    ).all()
    assert sorted(actions) == ["club_poste_attribue"] * 3 + ["club_poste_retire"]


def test_un_eleve_na_quun_poste(s: dict[str, Any]) -> None:
    assert poste(s, "tresorier_general", s["a_zoe"]).status_code == 409  # la présidente
    assert poste(s, "tresorier_general", s["a_ama"]).status_code == 200
    assert poste(s, "tresorier_general", s["a_ama"]).status_code == 409
    assert poste(s, "secretaire_general", s["a_ama"]).status_code == 409
    assert poste(s, "chef", s["a_ama"]).status_code == 422
    # Devenue présidente, elle rend son poste.
    assert president(s, s["a_ama"]).json()["bureau"] == []


def test_deux_attributions_simultanees(client: Any, s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    """Le même poste pour deux élèves, puis deux postes pour le même élève : jamais de doublon."""
    import asyncio

    from app.clubs import mon_club_sante
    from app.clubs.models import Poste
    from app.comptes.inscription import Refus
    from tests.conftest import AsyncSession, moteur_test

    async def attribuer(code: Poste, affiliation: Any) -> bool:
        async with AsyncSession(moteur_test, expire_on_commit=False) as db:
            auteur = await db.get_one(Utilisateur, s["encadreur"].id)
            try:
                await mon_club_sante.attribuer_poste(db, auteur, code, affiliation, "test")
            except Refus:
                return False
            return True

    async def ensemble(*paires: tuple[Poste, Any]) -> list[bool]:
        return list(await asyncio.gather(*(attribuer(*paire) for paire in paires)))

    def en_cours() -> list[PosteBureau]:
        return en_base(lambda db: db.scalars(select(PosteBureau).where(PosteBureau.retire_le.is_(None)))).all()

    asyncio.run(ensemble((Poste.tresorier_general, s["a_ama"]), (Poste.tresorier_general, s["a_kofi"])))
    assert len(en_cours()) == 1
    en_base(lambda db: db.execute(update(PosteBureau).values(retire_le=datetime.now(UTC))))
    reussites = asyncio.run(ensemble((Poste.tresorier_general, s["a_ama"]), (Poste.secretaire_general, s["a_ama"])))
    assert sorted(reussites) == [False, True]
    assert len(en_cours()) == 1


def test_un_membre_retire_ne_se_designe_plus(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    from app.clubs.models import Adhesion

    en_base(lambda db: db.execute(update(Adhesion).where(Adhesion.id == s["a_ama"]).values(etat="retiree")))
    assert president(s, s["a_ama"]).status_code == 409
    assert poste(s, "tresorier_general", s["a_ama"]).status_code == 409


def test_un_encadreur_parti_pendant_lattente_du_verrou_ne_decide_plus(
    s: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    """Le désistement confirmé tient le club ; la désignation, arrivée avant sa fin, ne doit pas passer après."""
    import asyncio

    from app.clubs import mon_club_sante
    from app.comptes.inscription import Refus
    from tests.conftest import AsyncSession, moteur_test

    async def scenario() -> int:
        async with AsyncSession(moteur_test) as equipe, AsyncSession(moteur_test, expire_on_commit=False) as db:
            await equipe.execute(select(Club).where(Club.id == s["club"].id).with_for_update())
            auteur = await db.get_one(Utilisateur, s["encadreur"].id)
            tache = asyncio.create_task(mon_club_sante.club_de_l_encadreur(db, auteur, verrouiller=True))
            await asyncio.sleep(0.5)
            assert not tache.done()
            await equipe.execute(update(Rattachement).values(etat="retire"))
            await equipe.commit()
            try:
                await tache
            except Refus as refus:
                return refus.statut
            return 200

    assert asyncio.run(scenario()) == 404


def test_une_fusion_libere_les_postes(s: dict[str, Any], en_base: Callable[..., Any]) -> None:
    from app.clubs import activation, affiliations

    poste(s, "tresorier_general", s["a_ama"])
    lieu = etablissement_de(en_base, "kara")

    async def verser(db: Any) -> None:
        cible = await activation.club_de(db, lieu)
        source = await db.get_one(Club, s["club"].id)
        par = await db.get_one(Utilisateur, s["encadreur"].id)
        await affiliations._verser(db, source, cible, par, None, None)

    en_base(verser)
    assert en_base(lambda db: db.scalar(select(PosteBureau.retire_le))) is not None


def test_quitter_le_club_libere_le_poste(
    s: dict[str, Any], en_base: Callable[..., Any], valider_demandes: Callable[..., int]
) -> None:
    poste(s, "tresorier_general", s["a_ama"])
    poste(s, "secretaire_general", s["a_kofi"])
    affiliations = s["nav_encadreur"].get(f"{MON_CLUB}/affiliations").json()["confirmees"]
    ama = next(a for a in affiliations if a["id"] == str(s["a_ama"]))
    assert ama["poste"] == "tresorier_general"
    corps = {"motif": "A quitté le lycée.", "version": ama["version"]}
    assert s["nav_encadreur"].post(f"{MON_CLUB}/affiliations/{ama['id']}/retirer", json=corps).status_code == 200
    assert valider_demandes() == 1
    assert [p["poste"] for p in s["nav_encadreur"].get(MON_CLUB).json()["bureau"]] == ["secretaire_general"]

    nav = connecter(s["nav_encadreur"].client, "kofi")
    version = nav.get("/api/eleves/moi").json()["version"]
    ailleurs = str(etablissement_de(en_base, "kara"))
    assert nav.patch("/api/eleves/moi", json={"version": version, "etablissement_id": ailleurs}).status_code == 200
    # Spec 079 : membre confirmé, l'élève garde son poste jusqu'à la validation du changement.
    assert len(s["nav_encadreur"].get(MON_CLUB).json()["bureau"]) == 1
    assert valider_demandes() == 1
    assert s["nav_encadreur"].get(MON_CLUB).json()["bureau"] == []
    assert len(en_base(lambda db: db.scalars(select(PosteBureau))).all()) == 2


def test_les_postes_se_voient_dans_le_club_et_jamais_en_public(s: dict[str, Any], client: Any) -> None:
    poste(s, "tresorier_general", s["a_ama"])
    adresse = f"/api/clubs/{s['club'].id}"
    membres = s["nav_membre"].get(f"{adresse}/membres").json()["membres"]
    assert {m["pseudonyme"]: m["poste"] for m in membres}["Ama du Golfe"] == "tresorier_general"
    assert s["nav_exterieur"].get(f"{adresse}/membres").status_code == 404
    for route in (adresse, "/api/clubs", "/api/clubs/carte", "/api/clubs/podium"):
        texte = client.get(route).text
        assert "tresorier" not in texte and '"poste"' not in texte and '"bureau"' not in texte
        assert '"intitule"' not in texte and "Trésor" not in texte


# Bureau à 21 postes (spec 072) -----------------------------------------------------------------------------------


def donner_sexe(en_base: Callable[..., Any], eleve: Utilisateur, sexe: Sexe) -> None:
    async def _donner(db: Any) -> None:
        db.add(FicheEleve(utilisateur_id=eleve.id, annee_scolaire="2026-2027", sexe=sexe))

    en_base(_donner)


def titres(en_base: Callable[..., Any], eleve: Utilisateur) -> list[str]:
    return en_base(
        lambda db: db.scalars(
            select(Notification.titre)
            .where(Notification.utilisateur_id == eleve.id, Notification.type == "club_poste")
            .order_by(Notification.cree_le)
        )
    ).all()


def test_lencadrant_voit_les_vingt_postes_ranges_par_groupe(s: dict[str, Any]) -> None:
    club = s["nav_encadreur"].get(MON_CLUB).json()
    assert len(club["postes"]) == 20
    assert [p["groupe"] for p in club["postes"]].count("coordination") == 14
    assert club["postes"][0] == {"poste": "vice_president", "groupe": "direction", "intitule": "Vice-président/e"}
    assert club["postes"][5]["intitule"] == "Coordonnateur/trice Axe 1 · Génie Imhotep"
    assert club["postes"][-1] == {"poste": "conseiller", "groupe": "conseil", "intitule": "Conseiller/e"}
    assert "communication" not in str(club["postes"])
    assert club["president_intitule"] == "Président/e"


def test_un_poste_daxe_saccorde_a_lelevee_dans_lespace_et_la_notification(
    s: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    donner_sexe(en_base, s["membre"], Sexe.feminin)
    donner_sexe(en_base, s["president"], Sexe.feminin)

    reponse = poste(s, "coordonnateur_adjoint_axe_3", s["a_ama"])

    assert reponse.status_code == 200, reponse.text
    club = reponse.json()
    attendu = "Coordonnatrice adjointe Axe 3 · Production TV et médias"
    assert club["bureau"][0]["intitule"] == attendu
    assert club["president_intitule"] == "Présidente"
    assert titres(en_base, s["membre"]) == [f"Tu es {attendu[0].lower()}{attendu[1:]} de {s['club'].nom}"]
    confirmees = {
        a["prenom"]: a["intitule"] for a in s["nav_encadreur"].get(f"{MON_CLUB}/affiliations").json()["confirmees"]
    }
    assert confirmees == {"Zoé": "Présidente", "Ama": attendu, "Kofi": None}
    membres = s["nav_membre"].get(f"/api/clubs/{s['club'].id}/membres").json()["membres"]
    assert {m["pseudonyme"]: m["intitule"] for m in membres}["Ama du Golfe"] == attendu

    s["nav_encadreur"].delete(f"{MON_CLUB}/bureau/coordonnateur_adjoint_axe_3")
    assert titres(en_base, s["membre"])[-1].startswith("Tu n'es plus coordonnatrice adjointe Axe 3")


@pytest.mark.parametrize("ancien", ["communication", "organisation"])
def test_un_ancien_poste_ne_sattribue_plus(s: dict[str, Any], ancien: str) -> None:
    reponse = poste(s, ancien, s["a_ama"])
    assert reponse.status_code == 422
    assert "ne fait plus partie du bureau" in reponse.json()["detail"]


def test_la_migration_retire_les_anciens_postes_et_garde_les_titulaires_renommes(
    s: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    from pathlib import Path

    from alembic.config import Config
    from sqlalchemy import text

    from alembic import command

    configuration = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    command.downgrade(configuration, "7e96cdb68bf0")
    try:

        async def anciens_postes(db: Any) -> None:
            for adhesion, code in ((s["a_ama"], "tresorier"), (s["a_kofi"], "communication")):
                await db.execute(
                    text("INSERT INTO poste_bureau (id, club_id, adhesion_id, poste) VALUES (:id, :club, :a, :p)"),
                    {"id": uuid7(), "club": s["club"].id, "a": adhesion, "p": code},
                )

        en_base(anciens_postes)
    finally:
        command.upgrade(configuration, "head")

    lignes = en_base(
        lambda db: db.execute(select(PosteBureau.adhesion_id, PosteBureau.poste, PosteBureau.retire_le))
    ).all()
    etats = {adhesion: (poste.value, retire is None) for adhesion, poste, retire in lignes}
    assert etats == {s["a_ama"]: ("tresorier_general", True), s["a_kofi"]: ("communication", False)}
    assert titres(en_base, s["kofi"]) == [f"Le bureau de {s['club'].nom} change"]
    assert titres(en_base, s["membre"]) == []
    # Kofi, libéré, reçoit un nouveau poste.
    assert poste(s, "conseiller", s["a_kofi"]).status_code == 200
