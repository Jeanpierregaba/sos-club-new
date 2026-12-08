"""Championnat Génie Imhotep : éditions et inscriptions (spec 068, ADR-0020).

Écrits avant le code : droits dans l'API pour la ressource, données de mineurs lues seulement par le club et l'équipe
habilitée (docs/RULES.md, docs/TESTING.md)."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.models import JournalAudit
from app.clubs.models import Adhesion, EtatAdhesion
from app.courriel import envoi as courriel
from app.notifications.models import Notification
from app.referentiel.models import Dre, Etablissement, Iesg
from tests.conftest import Navigateur
from tests.espace_club import connecter
from tests.genie import (
    ADMIN,
    CLUB,
    TOUT,
    ClubTest,
    aujourdhui,
    collaborateur,
    entree_edition,
    fiche,
    inscrire,
    monter_club,
    ouvrir_edition,
    reussi,
)

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def chef(client: TestClient, creer_collaborateur: Callable[..., Any]) -> Navigateur:
    return collaborateur(client, creer_collaborateur, "chef.genie", droits=TOUT)


@pytest.fixture
def edition(chef: Navigateur) -> dict[str, Any]:
    return ouvrir_edition(chef)


@pytest.fixture
def club(
    client: TestClient,
    en_base: Callable[..., Any],
    creer_eleve: Callable[..., Any],
    creer_encadreur: Callable[..., Any],
    creer_club: Callable[..., Any],
) -> ClubTest:
    return monter_club(client, en_base, creer_eleve, creer_encadreur, creer_club)


def journal(en_base: Callable[..., Any], prefixe: str = "genie_") -> list[tuple[str, dict[str, Any]]]:
    lignes = en_base(
        lambda db: db.execute(
            select(JournalAudit.action, JournalAudit.details)
            .where(JournalAudit.action.like(f"{prefixe}%"))
            .order_by(JournalAudit.quand)
        )
    )
    return [(action, details or {}) for action, details in lignes]


def autre_etablissement(en_base: Callable[..., Any], dre: str, sauf: Any) -> Any:
    return en_base(
        lambda db: db.scalar(
            select(Etablissement.id)
            .join(Iesg, Iesg.id == Etablissement.iesg_id)
            .join(Dre, Dre.code == Iesg.dre_code)
            .where(Dre.code == dre, Etablissement.id != sauf)
            .order_by(Etablissement.nom)
            .limit(1)
        )
    )


# Éditions -----------------------------------------------------------------------------------------------------


def test_lequipe_nationale_ouvre_une_edition(chef: Navigateur, en_base: Callable[..., Any]) -> None:
    edition = ouvrir_edition(chef)

    assert (edition["numero"], edition["annee_scolaire"], edition["ouverte"]) == (2, "2026-2027", True)
    assert [e["id"] for e in reussi(chef.get(f"{ADMIN}/editions"))["editions"]] == [edition["id"]]
    assert [a for a, _ in journal(en_base)] == ["genie_edition_creee"]


def test_une_seule_edition_ouverte_a_la_fois(chef: Navigateur) -> None:
    ouvrir_edition(chef)

    reponse = chef.post(f"{ADMIN}/editions", json=entree_edition(numero=3))

    assert reponse.status_code == 422
    assert "déjà ouverte" in reponse.json()["detail"]


def test_un_numero_ou_une_annee_deja_pris(chef: Navigateur) -> None:
    ouvrir_edition(chef)
    jour = aujourdhui()
    plus_tard = {"inscriptions_du": str(jour + timedelta(days=200)), "inscriptions_au": str(jour + timedelta(days=230))}

    assert chef.post(f"{ADMIN}/editions", json=entree_edition(numero=2, **plus_tard)).status_code == 409


def test_une_edition_se_cree_au_niveau_national_seulement(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    dre = collaborateur(client, creer_collaborateur, "dre.kara", droits=TOUT, perimetre_dre="kara")

    assert dre.post(f"{ADMIN}/editions", json=entree_edition()).status_code == 403


def test_apres_une_inscription_seule_la_cloture_peut_reculer(
    chef: Navigateur, edition: dict[str, Any], club: ClubTest
) -> None:
    reussi(club.encadrant.put(CLUB, json=fiche(club)))
    jour = aujourdhui()

    avancee = chef.patch(
        f"{ADMIN}/editions/{edition['id']}",
        json={"version": edition["version"], "inscriptions_du": str(jour - timedelta(days=5))},
    )
    reculee = chef.patch(
        f"{ADMIN}/editions/{edition['id']}",
        json={"version": edition["version"], "inscriptions_au": str(jour + timedelta(days=45))},
    )

    assert avancee.status_code == 409
    assert reussi(reculee)["inscriptions_au"] == str(jour + timedelta(days=45))


# Fiche de l'encadrant -----------------------------------------------------------------------------------------


def test_lencadrant_voit_ledition_ouverte_et_les_membres_de_son_club(edition: dict[str, Any], club: ClubTest) -> None:
    vue = reussi(club.encadrant.get(CLUB))

    assert vue["edition"]["id"] == edition["id"] and vue["edition"]["ouverte"] is True
    assert vue["inscription"] is None
    assert {m["eleve_id"] for m in vue["membres"]} == {str(e.id) for e in club.eleves}
    assert vue["membres"][0].keys() >= {"nom", "prenoms", "classe", "pseudonyme"}
    assert {e["encadreur_id"] for e in vue["encadrants"]} == {str(e.id) for e in club.encadreurs}
    assert vue["club"]["prefecture"] is not None or vue["club"]["etablissement"]


def test_un_brouillon_puis_lenvoi(edition: dict[str, Any], club: ClubTest, en_base: Callable[..., Any]) -> None:
    brouillon = reussi(club.encadrant.put(CLUB, json=fiche(club, titulaires=4, remplacants=0)))["inscription"]
    assert brouillon["etat"] == "brouillon" and len(brouillon["titulaires"]) == 4

    envoi = club.encadrant.post(f"{CLUB}/envoyer", json={"version": brouillon["version"], "attestation": True})
    assert envoi.status_code == 422
    assert "6 titulaires" in envoi.json()["detail"]

    inscription = inscrire(club, version=brouillon["version"])["inscription"]

    assert inscription["etat"] == "envoyee"
    assert inscription["envoyee_le"] is not None and inscription["envoyee_par"]
    assert [p["classe"] for p in inscription["titulaires"]] == ["2nde"] * 6
    assert len(inscription["remplacants"]) == 2
    assert inscription["encadrants"][0]["telephone"] == "+22890000001"
    assert [a for a, _ in journal(en_base)][-1] == "genie_inscription_envoyee"


def test_sans_attestation_lenvoi_est_refuse(edition: dict[str, Any], club: ClubTest) -> None:
    version = reussi(club.encadrant.put(CLUB, json=fiche(club)))["inscription"]["version"]

    reponse = club.encadrant.post(f"{CLUB}/envoyer", json={"version": version, "attestation": False})

    assert reponse.status_code == 422


def test_le_nom_et_la_classe_viennent_du_compte(edition: dict[str, Any], club: ClubTest) -> None:
    entree = fiche(club)
    entree["titulaires"][0] |= {"nom": "Faux", "prenoms": "Nom", "classe": "tle"}

    titulaire = reussi(club.encadrant.put(CLUB, json=entree))["inscription"]["titulaires"][0]

    assert (titulaire["nom"], titulaire["prenoms"], titulaire["classe"]) == ("Kodjo", "Jean", "2nde")


def test_un_second_encadrant_modifie_la_meme_inscription(
    client: TestClient, edition: dict[str, Any], club: ClubTest
) -> None:
    premiere = reussi(club.encadrant.put(CLUB, json=fiche(club, titulaires=5)))["inscription"]
    second = connecter(client, "enc2")

    vue = reussi(second.get(CLUB))["inscription"]
    assert vue["id"] == premiere["id"]

    # Créer une seconde fiche (sans version) est refusé : il n'y en a qu'une par club.
    assert second.put(CLUB, json=fiche(club)).status_code == 409
    modifiee = reussi(second.put(CLUB, json=fiche(club, version=vue["version"])))["inscription"]
    assert modifiee["id"] == premiere["id"] and len(modifiee["titulaires"]) == 6


def test_deux_modifications_simultanees(edition: dict[str, Any], club: ClubTest) -> None:
    version = reussi(club.encadrant.put(CLUB, json=fiche(club)))["inscription"]["version"]
    reussi(club.encadrant.put(CLUB, json=fiche(club, version=version)))

    reponse = club.encadrant.put(CLUB, json=fiche(club, version=version))

    assert reponse.status_code == 409
    assert "recharge" in reponse.json()["detail"]


@pytest.mark.parametrize(
    ("changement", "message"),
    [
        ("etranger", "membre du club"),
        ("double", "à la fois"),
        ("trop_de_remplacants", "6 remplaçants"),
        ("trop_dencadrants", "3 encadrants"),
        ("encadrant_etranger", "rattaché"),
    ],
)
def test_les_regles_de_la_fiche(
    edition: dict[str, Any],
    club: ClubTest,
    creer_eleve: Callable[..., Any],
    creer_encadreur: Callable[..., Any],
    changement: str,
    message: str,
) -> None:
    entree = fiche(club)
    if changement == "etranger":
        dehors = creer_eleve("dehors", "Pas du club", dre="kara")
        entree["titulaires"][0]["eleve_id"] = str(dehors.id)
    elif changement == "double":
        entree["remplacants"][0]["eleve_id"] = entree["titulaires"][0]["eleve_id"]
    elif changement == "trop_de_remplacants":
        entree["remplacants"] = entree["remplacants"] * 4
    elif changement == "trop_dencadrants":
        entree["encadrants"] = [str(club.encadreurs[0].id)] * 4
    else:
        autre = creer_encadreur("enc.autre", dre="kara")
        entree["encadrants"] = [str(autre.id)]

    reponse = club.encadrant.put(CLUB, json=entree)

    assert reponse.status_code == 422
    assert message in reponse.json()["detail"]


def test_un_eleve_inscrit_par_un_autre_club_est_refuse(
    client: TestClient,
    edition: dict[str, Any],
    club: ClubTest,
    en_base: Callable[..., Any],
    creer_eleve: Callable[..., Any],
    creer_encadreur: Callable[..., Any],
    creer_club: Callable[..., Any],
) -> None:
    inscrire(club)
    autre = monter_club(
        client, en_base, creer_eleve, creer_encadreur, creer_club, prefixe="b",
        etablissement_id=autre_etablissement(en_base, "grand-lome", club.etablissement_id),
    )  # fmt: skip

    # L'élève a changé de club depuis l'inscription du premier.
    async def changer(db: AsyncSession) -> None:
        adhesion = await db.scalar(select(Adhesion).where(Adhesion.eleve_id == club.eleves[1].id))
        assert adhesion is not None
        adhesion.etat = EtatAdhesion.retiree
        db.add(Adhesion(eleve_id=club.eleves[1].id, club_id=autre.club.id, etat=EtatAdhesion.active))

    en_base(changer)
    entree = fiche(autre)
    entree["titulaires"][0]["eleve_id"] = str(club.eleves[1].id)

    reponse = autre.encadrant.put(CLUB, json=entree)

    assert reponse.status_code == 422
    assert "déjà inscrit" in reponse.json()["detail"]


def test_un_eleve_parti_est_signale(edition: dict[str, Any], club: ClubTest, en_base: Callable[..., Any]) -> None:
    inscrire(club)

    async def partir(db: AsyncSession) -> None:
        adhesion = await db.scalar(select(Adhesion).where(Adhesion.eleve_id == club.eleves[2].id))
        assert adhesion is not None
        adhesion.etat = EtatAdhesion.retiree

    en_base(partir)

    titulaires = reussi(club.encadrant.get(CLUB))["inscription"]["titulaires"]
    assert [t["membre"] for t in titulaires] == [True, True, False, True, True, True]


def test_hors_des_dates_rien_ne_change(chef: Navigateur, club: ClubTest) -> None:
    jour = aujourdhui()
    ouvrir_edition(chef, inscriptions_du=str(jour + timedelta(days=3)), inscriptions_au=str(jour + timedelta(days=30)))

    vue = reussi(club.encadrant.get(CLUB))
    assert vue["edition"]["ouverte"] is False

    reponse = club.encadrant.put(CLUB, json=fiche(club))
    assert reponse.status_code == 409


def test_un_encadrant_sans_club_ou_un_eleve_ne_voit_rien(
    client: TestClient, edition: dict[str, Any], club: ClubTest, creer_encadreur: Callable[..., Any]
) -> None:
    creer_encadreur("seul", dre="kara")

    assert connecter(client, "seul").get(CLUB).status_code == 404
    assert connecter(client, "eleve1").get(CLUB).status_code == 403


def test_une_inscription_validee_puis_modifiee_repasse_en_validation(
    chef: Navigateur, edition: dict[str, Any], club: ClubTest
) -> None:
    inscription = inscrire(club)["inscription"]
    reussi(chef.post(f"{ADMIN}/inscriptions/{inscription['id']}/valider", json={"version": inscription["version"]}))
    version = reussi(club.encadrant.get(CLUB))["inscription"]["version"]

    modifiee = reussi(club.encadrant.put(CLUB, json=fiche(club, version=version, remplacants=1)))["inscription"]

    assert modifiee["etat"] == "envoyee"


# Côté équipe ---------------------------------------------------------------------------------------------------


def test_lequipe_valide_et_les_encadrants_sont_prevenus(
    chef: Navigateur, edition: dict[str, Any], club: ClubTest, en_base: Callable[..., Any]
) -> None:
    inscription = inscrire(club)["inscription"]

    liste = reussi(chef.get(f"{ADMIN}/editions/{edition['id']}/inscriptions"))["inscriptions"]
    assert [(i["id"], i["etat"], i["titulaires"]) for i in liste] == [(inscription["id"], "envoyee", 6)]
    detail = reussi(chef.get(f"{ADMIN}/inscriptions/{inscription['id']}"))
    assert detail["titulaires"][0]["nom"] == "Kodjo" and detail["chef_telephone"] == "+22891000000"

    validee = reussi(
        chef.post(f"{ADMIN}/inscriptions/{inscription['id']}/valider", json={"version": detail["version"]})
    )

    assert validee["etat"] == "validee"
    notes = en_base(lambda db: db.scalars(select(Notification.utilisateur_id).where(Notification.type.like("genie_%"))))
    assert set(notes) == {e.id for e in club.encadreurs}
    assert journal(en_base)[-1][0] == "genie_inscription_validee"


def test_lequipe_renvoie_avec_un_motif_meme_apres_la_cloture(
    chef: Navigateur, edition: dict[str, Any], club: ClubTest, en_base: Callable[..., Any]
) -> None:
    inscription = inscrire(club)["inscription"]

    sans_motif = chef.post(
        f"{ADMIN}/inscriptions/{inscription['id']}/renvoyer", json={"version": inscription["version"]}
    )
    assert sans_motif.status_code == 422
    renvoyee = reussi(
        chef.post(
            f"{ADMIN}/inscriptions/{inscription['id']}/renvoyer",
            json={"version": inscription["version"], "motif": "Le contact du chef d'établissement est incomplet."},
        )
    )
    assert renvoyee["etat"] == "a_corriger"
    # La clôture passe : l'encadrant peut encore corriger ce renvoi.
    en_base(lambda db: _fermer(db, edition["id"]))

    vue = reussi(club.encadrant.get(CLUB))
    assert vue["edition"]["ouverte"] is False and vue["inscription"]["motif"].startswith("Le contact")
    corrigee = inscrire(club, version=vue["inscription"]["version"])["inscription"]
    assert corrigee["etat"] == "envoyee"


async def _fermer(db: AsyncSession, edition_id: str) -> None:
    from sqlalchemy import update

    from app.genie_imhotep.models import Edition

    jour = aujourdhui()
    await db.execute(
        update(Edition)
        .where(Edition.id == edition_id)
        .values(inscriptions_du=jour - timedelta(days=10), inscriptions_au=jour - timedelta(days=1))
    )


def test_une_dre_ne_voit_que_ses_clubs(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    edition: dict[str, Any],
    club: ClubTest,
) -> None:
    inscription = inscrire(club)["inscription"]
    kara = collaborateur(client, creer_collaborateur, "dre.kara", droits=TOUT, perimetre_dre="kara")
    golfe = collaborateur(client, creer_collaborateur, "dre.lome", droits=TOUT, perimetre_dre="grand-lome")

    assert reussi(kara.get(f"{ADMIN}/editions/{edition['id']}/inscriptions"))["inscriptions"] == []
    assert kara.get(f"{ADMIN}/inscriptions/{inscription['id']}").status_code == 404
    valider = {"version": inscription["version"]}
    assert kara.post(f"{ADMIN}/inscriptions/{inscription['id']}/valider", json=valider).status_code == 404
    assert reussi(golfe.post(f"{ADMIN}/inscriptions/{inscription['id']}/valider", json=valider))["etat"] == "validee"


def test_sans_le_droit_de_consulter_ou_dapprouver(
    client: TestClient, creer_collaborateur: Callable[..., Any], edition: dict[str, Any], club: ClubTest
) -> None:
    inscription = inscrire(club)["inscription"]
    lecteur = collaborateur(
        client,
        creer_collaborateur,
        "lecteur",
        droits={("tableau_de_bord", "consulter"), ("genie_imhotep", "consulter")},
    )
    autre = collaborateur(client, creer_collaborateur, "autre", droits={("tableau_de_bord", "consulter")})

    assert autre.get(f"{ADMIN}/editions/{edition['id']}/inscriptions").status_code == 403
    assert reussi(lecteur.get(f"{ADMIN}/inscriptions/{inscription['id']}"))["etat"] == "envoyee"
    valider = {"version": inscription["version"]}
    assert lecteur.post(f"{ADMIN}/inscriptions/{inscription['id']}/valider", json=valider).status_code == 403
    assert lecteur.get(f"{ADMIN}/editions/{edition['id']}/export.csv").status_code == 403


def test_lexport_csv_est_journalise_et_neutralise(
    chef: Navigateur, edition: dict[str, Any], club: ClubTest, en_base: Callable[..., Any]
) -> None:
    entree = fiche(club)
    entree["commune"] = "=HYPERLIEN(1)"
    version = reussi(club.encadrant.put(CLUB, json=entree))["inscription"]["version"]
    reussi(club.encadrant.post(f"{CLUB}/envoyer", json={"version": version, "attestation": True}))

    reponse = chef.get(f"{ADMIN}/editions/{edition['id']}/export.csv")

    assert reponse.status_code == 200
    assert reponse.headers["content-type"].startswith("text/csv")
    texte = reponse.content.decode("utf-8-sig")
    assert "Club Santé Test" in texte and "Kodjo" in texte
    assert "'=HYPERLIEN(1)" in texte
    assert journal(en_base)[-1][0] == "genie_export"


def test_le_journal_ne_garde_ni_nom_ni_contact(
    chef: Navigateur, edition: dict[str, Any], club: ClubTest, en_base: Callable[..., Any]
) -> None:
    inscription = inscrire(club)["inscription"]
    reussi(chef.post(f"{ADMIN}/inscriptions/{inscription['id']}/valider", json={"version": inscription["version"]}))

    texte = str(journal(en_base))
    for interdit in ("Kodjo", "+228", "proviseur@", "Amegee"):
        assert interdit not in texte


def test_un_eleve_efface_reste_ancien_membre_sans_contact(
    edition: dict[str, Any], club: ClubTest, en_base: Callable[..., Any]
) -> None:
    from app.comptes import effacement
    from app.genie_imhotep.models import Participant

    entree = fiche(club)
    entree["titulaires"][3]["contact"] = "+228 90 11 22 33"
    reussi(club.encadrant.put(CLUB, json=entree))
    cible = club.eleves[3].id

    en_base(lambda db: effacement.effacer(db, cible, par="equipe", auteur=None, motif="Demande des parents."))

    titulaire = reussi(club.encadrant.get(CLUB))["inscription"]["titulaires"][3]
    assert (titulaire["nom"], titulaire["contact"], titulaire["membre"]) == ("Ancien membre", None, False)
    assert en_base(lambda db: db.scalar(select(Participant.contact).where(Participant.eleve_id == cible))) is None


# Récapitulatif par e-mail (spec 071) ----------------------------------------------------------------------------


def courriels(monkeypatch: pytest.MonkeyPatch, erreur: type[Exception] | None = None) -> list[dict[str, str | None]]:
    """Les e-mails « envoyés » ; `erreur` simule un serveur qui refuse l'envoi."""
    envoyes: list[dict[str, str | None]] = []

    async def envoyer(destinataire: str, sujet: str, texte: str, html: str | None = None) -> None:
        envoyes.append({"a": destinataire, "sujet": sujet, "texte": texte, "html": html})
        if erreur is not None:
            raise erreur

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    return envoyes


def envoyer_fiche(club: ClubTest, **changements: Any) -> dict[str, Any]:
    entree = fiche(club) | changements
    version = reussi(club.encadrant.put(CLUB, json=entree))["inscription"]["version"]
    return reussi(club.encadrant.post(f"{CLUB}/envoyer", json={"version": version, "attestation": True}))


def test_lenvoi_adresse_le_recapitulatif_a_chaque_encadrant_inscrit(
    edition: dict[str, Any], club: ClubTest, en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    envoyes = courriels(monkeypatch)
    en_base(lambda db: _nommer(db, club.eleves[0].id, "Afi", "Mensah"))
    titulaires = fiche(club)["titulaires"]
    titulaires[0]["contact"] = "+22899000001"

    envoyer_fiche(club, titulaires=titulaires, encadrants=[str(e.id) for e in club.encadreurs])

    assert sorted(e["a"] for e in envoyes) == ["enc1@ecole.tg", "enc2@ecole.tg"]
    texte = str(envoyes[0]["texte"])
    assert "Génie Imhotep" in str(envoyes[0]["sujet"])
    for attendu in (
        "Club Santé Test", "Komi Amegee", "+22891000000", "proviseur@lycee.tg", "Afi Mensah", "2nde",
        "+22899000001", "+22890000001", "+22890000002", "Golfe 1", "validation",
    ):  # fmt: skip
        assert attendu in texte, attendu
    assert texte.index("Titulaires") < texte.index("Remplaçants") < texte.index("Encadrants")
    assert "Afi Mensah" in str(envoyes[0]["html"])
    # Le journal ne reprend ni nom ni contact (spec 068).
    assert "+22899000001" not in str(journal(en_base))


def test_un_nouvel_envoi_apres_correction_renvoie_le_recapitulatif(
    chef: Navigateur, edition: dict[str, Any], club: ClubTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    envoyes = courriels(monkeypatch)
    inscription = envoyer_fiche(club)["inscription"]
    reussi(
        chef.post(
            f"{ADMIN}/inscriptions/{inscription['id']}/renvoyer",
            json={"version": inscription["version"], "motif": "Le contact du chef d'établissement est incomplet."},
        )
    )
    assert len(envoyes) == 1

    version = reussi(club.encadrant.get(CLUB))["inscription"]["version"]
    envoyer_fiche(club, version=version, chef_telephone="+22891999999")

    assert [e["a"] for e in envoyes] == ["enc1@ecole.tg", "enc1@ecole.tg"]
    assert "+22891999999" in str(envoyes[1]["texte"])


def test_modifier_une_fiche_envoyee_renvoie_le_recapitulatif_aux_encadrants_inscrits(
    edition: dict[str, Any], club: ClubTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Une fiche envoyée qui change repart en validation : c'est un nouvel envoi. Un encadrant ajouté le reçoit, et
    l'auteur de la modification, absent de la fiche, ne reçoit rien."""
    envoyes = courriels(monkeypatch)
    inscription = envoyer_fiche(club, encadrants=[str(club.encadreurs[1].id)])["inscription"]
    assert [e["a"] for e in envoyes] == ["enc2@ecole.tg"]

    modifiee = fiche(club, version=inscription["version"]) | {
        "chef_telephone": "+22891999999",
        "encadrants": [str(club.encadreurs[1].id), str(club.encadreurs[0].id)],
    }
    vue = reussi(club.encadrant.put(CLUB, json=modifiee))

    assert vue["inscription"]["etat"] == "envoyee"
    assert [e["a"] for e in envoyes[1:]] == ["enc2@ecole.tg", "enc1@ecole.tg"]
    assert "+22891999999" in str(envoyes[1]["texte"])

    # Un brouillon enregistré n'envoie rien.
    assert len(envoyes) == 3


@pytest.mark.parametrize("erreur", [courriel.EnvoiImpossible, RuntimeError])
def test_un_email_qui_ne_part_pas_nannule_pas_lenvoi(
    edition: dict[str, Any], club: ClubTest, monkeypatch: pytest.MonkeyPatch, erreur: type[Exception]
) -> None:
    envoyes = courriels(monkeypatch, erreur)

    vue = envoyer_fiche(club, encadrants=[str(e.id) for e in club.encadreurs])

    assert vue["inscription"]["etat"] == "envoyee"
    # Un échec pour l'un n'empêche pas l'envoi aux autres.
    assert len(envoyes) == 2


def test_un_envoi_refuse_nenvoie_aucun_email(
    edition: dict[str, Any], club: ClubTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    envoyes = courriels(monkeypatch)
    version = reussi(club.encadrant.put(CLUB, json=fiche(club)))["inscription"]["version"]
    refuse = club.encadrant.post(f"{CLUB}/envoyer", json={"version": version, "attestation": False})
    assert refuse.status_code == 422
    assert envoyes == []


async def _nommer(db: AsyncSession, utilisateur_id: Any, prenom: str, nom: str) -> None:
    from sqlalchemy import update

    from app.comptes.models import Utilisateur

    await db.execute(update(Utilisateur).where(Utilisateur.id == utilisateur_id).values(prenom=prenom, nom=nom))
