"""Un encadrant validé qui change d'établissement repasse par la validation de l'équipe (spec 077). Écrits avant le
code : la validation ouvre l'accès aux données des élèves (docs/TESTING.md)."""

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.admin.models import JournalAudit
from app.clubs.models import RATTACHEMENT_EN_COURS, Club, EtatClub, EtatRattachement, Rattachement
from app.comptes.models import Utilisateur
from app.courriel import envoi as courriel
from app.encadreurs.models import Encadreur, EtatVerification
from app.notifications.models import Notification
from app.points.models import MouvementPoints
from app.referentiel.models import Etablissement, StatutEtablissement
from tests.activation import club_id_de, peupler, rattacher, recalculer
from tests.conftest import Navigateur, connecter_admin, etablissement_de
from tests.espace_club import connecter

ESPACE = "/api/encadreurs/moi"
FILE = "/api/admin/encadreurs"
MON_CLUB = "/api/clubs/mon-club-sante"
OUBLI = "/api/comptes/mot-de-passe-oublie"
VERIFICATION = {("encadreurs", "consulter"), ("encadreurs", "approuver")}

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def envois(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Les e-mails de décision partis : (sujet, texte)."""
    partis: list[tuple[str, str]] = []

    async def envoyer(destinataire: str, sujet: str, texte: str, html: str | None = None) -> None:
        partis.append((sujet, texte))

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    return partis


@pytest.fixture
def lome(en_base: Callable[..., Any]) -> UUID:
    return etablissement_de(en_base, "grand-lome")


@pytest.fixture
def kara(en_base: Callable[..., Any]) -> UUID:
    return etablissement_de(en_base, "kara")


@pytest.fixture
def prof(creer_encadreur: Callable[..., Utilisateur], en_base: Callable[..., Any], lome: UUID) -> Utilisateur:
    """Un encadrant validé, rattaché au club de son établissement de Lomé."""
    compte = creer_encadreur("prof", etablissement_id=lome)
    rattacher(en_base, compte.id, lome)
    return compte


def modifier(navigateur: Any, **champs: Any) -> Any:
    version = navigateur.get(ESPACE).json()["version"]
    return navigateur.patch(ESPACE, json={"version": version} | champs)


def changer(client: Any, etablissement_id: UUID) -> Navigateur:
    navigateur = connecter(client, "prof")
    reponse = modifier(navigateur, etablissement_id=str(etablissement_id))
    assert reponse.status_code == 200, reponse.text
    return navigateur


def verificateur(client: Any, creer_collaborateur: Callable[..., Any], identifiant: str = "verif", **options: Any):
    creer_collaborateur(identifiant, droits=VERIFICATION, double_auth=True, **options)
    navigateur = Navigateur(client)
    connecter_admin(navigateur, identifiant)  # type: ignore[arg-type]
    return navigateur


def profil(en_base: Callable[..., Any], utilisateur_id: UUID) -> Encadreur:
    return en_base(lambda db: db.get(Encadreur, utilisateur_id))


def clubs_en_cours(en_base: Callable[..., Any], utilisateur_id: UUID) -> list[UUID]:
    """Les établissements des clubs où l'encadrant a un rattachement en cours."""
    return list(
        en_base(
            lambda db: db.scalars(
                select(Club.etablissement_id)
                .join(Rattachement, Rattachement.club_id == Club.id)
                .where(Rattachement.encadreur_id == utilisateur_id, Rattachement.etat.in_(RATTACHEMENT_EN_COURS))
            )
        )
    )


def journal(en_base: Callable[..., Any], action: str) -> list[JournalAudit]:
    return en_base(lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action == action))).all()


def notifications(en_base: Callable[..., Any], utilisateur_id: UUID, type_: str) -> list[Notification]:
    return en_base(
        lambda db: db.scalars(
            select(Notification).where(Notification.utilisateur_id == utilisateur_id, Notification.type == type_)
        )
    ).all()


# Le changement -------------------------------------------------------------------------------------------------


def test_changer_detablissement_remet_en_attente_sans_rattacher(
    client: TestClient, prof: Utilisateur, en_base: Callable[..., Any], lome: UUID, kara: UUID
) -> None:
    avant = profil(en_base, prof.id).demande_le

    espace = changer(client, kara).get(ESPACE).json()

    assert (espace["etat"], espace["etablissement"]["id"]) == ("en_attente", str(kara))
    assert espace["etablissement_precedent"]["id"] == str(lome)
    assert (espace["decide_le"], espace["points"]) == (None, None)
    apres = profil(en_base, prof.id)
    assert apres.demande_le > avant
    assert (apres.decide_le, apres.decide_par) == (None, None)
    assert clubs_en_cours(en_base, prof.id) == []


def test_lancien_club_est_recalcule(
    client: TestClient, prof: Utilisateur, en_base: Callable[..., Any], lome: UUID, kara: UUID
) -> None:
    peupler(en_base, lome, 2, 21)
    club_id = club_id_de(en_base, lome)
    assert recalculer(en_base, club_id) is EtatClub.actif

    changer(client, kara)

    assert en_base(lambda db: db.get(Club, club_id)).etat is EtatClub.en_regularisation


def test_aucun_acces_pendant_lattente(client: TestClient, prof: Utilisateur, kara: UUID) -> None:
    navigateur = connecter(client, "prof")
    assert navigateur.get(MON_CLUB).status_code == 200
    assert navigateur.get("/api/cartes/moi").json()["valide"] is True

    changer(client, kara)

    assert navigateur.get(MON_CLUB).status_code == 403
    carte = navigateur.get("/api/cartes/moi").json()
    assert (carte["valide"], carte["cause"]) == (False, "non_verifie")


def test_les_autres_champs_ne_demandent_aucune_validation(
    client: TestClient, prof: Utilisateur, en_base: Callable[..., Any], lome: UUID
) -> None:
    reponse = modifier(
        connecter(client, "prof"),
        etablissement_id=str(lome), fonction="sante", discipline="SVT", telephone="91000000",
    )  # fmt: skip

    assert reponse.status_code == 200, reponse.text
    assert (reponse.json()["etat"], reponse.json()["etablissement_precedent"]) == ("actif", None)
    assert clubs_en_cours(en_base, prof.id) == [lome]
    assert journal(en_base, "encadreur_change_etablissement") == []
    assert len(journal(en_base, "profil_encadreur_modifie")) == 1


@pytest.mark.parametrize("cas", ["inconnu", "inactif"])
def test_un_etablissement_refuse_laisse_lencadrant_actif(
    client: TestClient, prof: Utilisateur, en_base: Callable[..., Any], lome: UUID, kara: UUID, cas: str
) -> None:
    if cas == "inactif":
        en_base(
            lambda db: db.execute(
                update(Etablissement).where(Etablissement.id == kara).values(statut=StatutEtablissement.inactif)
            )
        )

    reponse = modifier(connecter(client, "prof"), etablissement_id=str(kara if cas == "inactif" else uuid4()))

    assert reponse.status_code == 422
    assert profil(en_base, prof.id).etat is EtatVerification.actif
    assert clubs_en_cours(en_base, prof.id) == [lome]


def test_un_encadrant_jamais_valide_nest_pas_une_revalidation(
    client: TestClient, creer_encadreur: Callable[..., Utilisateur], en_base: Callable[..., Any], lome: UUID, kara: UUID
) -> None:
    compte = creer_encadreur("prof", etablissement_id=lome, etat=EtatVerification.en_attente)
    avant = profil(en_base, compte.id).demande_le

    espace = changer(client, kara).get(ESPACE).json()

    assert (espace["etat"], espace["etablissement_precedent"]) == ("en_attente", None)
    assert profil(en_base, compte.id).demande_le == avant
    assert journal(en_base, "encadreur_change_etablissement") == []


def test_un_second_changement_garde_letablissement_valide_et_la_place_dans_la_file(
    client: TestClient, prof: Utilisateur, en_base: Callable[..., Any], lome: UUID, kara: UUID
) -> None:
    navigateur = changer(client, kara)
    demande_le = profil(en_base, prof.id).demande_le

    for suivant in (etablissement_de(en_base, "savanes"), lome):
        # Le retour à l'ancien établissement attend aussi la décision de l'équipe.
        espace = modifier(navigateur, etablissement_id=str(suivant)).json()
        assert (espace["etat"], espace["etablissement_precedent"]["id"]) == ("en_attente", str(lome))

    assert profil(en_base, prof.id).demande_le == demande_le
    assert clubs_en_cours(en_base, prof.id) == []


def test_le_journal_garde_lancien_et_le_nouvel_etablissement(
    client: TestClient, prof: Utilisateur, en_base: Callable[..., Any], lome: UUID, kara: UUID
) -> None:
    changer(client, kara)

    (entree,) = journal(en_base, "encadreur_change_etablissement")
    assert (entree.cible_id, entree.perimetre) == (str(prof.id), "kara")
    assert entree.details == {"avant": {"etablissement_id": str(lome)}, "apres": {"etablissement_id": str(kara)}}
    assert journal(en_base, "profil_encadreur_modifie") == []


# La décision ---------------------------------------------------------------------------------------------------


def test_la_file_montre_lancien_et_le_nouvel_etablissement(
    client: TestClient,
    prof: Utilisateur,
    creer_encadreur: Callable[..., Utilisateur],
    creer_collaborateur: Callable[..., Any],
    lome: UUID,
    kara: UUID,
) -> None:
    creer_encadreur("nouveau", etat=EtatVerification.en_attente)
    changer(client, kara)

    demandes = {d["identifiant"]: d for d in verificateur(client, creer_collaborateur).get(FILE).json()["demandes"]}

    assert demandes["prof"]["etablissement"]["id"] == str(kara)
    assert demandes["prof"]["etablissement_precedent"]["id"] == str(lome)
    assert demandes["prof"]["etablissement_precedent"]["dre_code"] == "grand-lome"
    assert demandes["nouveau"]["etablissement_precedent"] is None


def test_valider_rattache_au_nouveau_club_sans_seconde_bienvenue(
    client: TestClient,
    creer_encadreur: Callable[..., Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    envois: list[tuple[str, str]],
    lome: UUID,
    kara: UUID,
) -> None:
    prof = creer_encadreur("prof", etablissement_id=lome, etat=EtatVerification.en_attente)
    equipe = verificateur(client, creer_collaborateur)
    assert equipe.post(f"{FILE}/{prof.id}/activer").status_code == 200
    assert notifications(en_base, prof.id, "changement_etablissement_valide") == []
    navigateur = changer(client, kara)

    reponse = equipe.post(f"{FILE}/{prof.id}/activer")

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["etat"] == "actif"
    assert profil(en_base, prof.id).etablissement_precedent_id is None
    assert clubs_en_cours(en_base, prof.id) == [kara]
    assert navigateur.get(MON_CLUB).status_code == 200
    assert navigateur.get("/api/cartes/moi").json()["valide"] is True
    bienvenues = en_base(
        lambda db: db.scalars(select(MouvementPoints).where(MouvementPoints.utilisateur_id == prof.id))
    ).all()
    assert len(bienvenues) == 1
    (avis,) = notifications(en_base, prof.id, "changement_etablissement_valide")
    assert "Ton changement d'établissement est validé" in avis.titre
    inscription, changement = envois
    assert "inscription" in inscription[1]
    assert "établissement" in changement[0] and "inscription" not in changement[1]
    derniere = max(journal(en_base, "encadreur_active"), key=lambda e: e.quand)
    assert derniere.details == {"avant": {"etablissement_id": str(lome)}, "apres": {"etablissement_id": str(kara)}}


def test_refuser_laisse_sans_rattachement_puis_le_retour_se_revalide(
    client: TestClient,
    prof: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    envois: list[tuple[str, str]],
    lome: UUID,
    kara: UUID,
) -> None:
    navigateur = changer(client, kara)
    equipe = verificateur(client, creer_collaborateur)

    assert equipe.post(f"{FILE}/{prof.id}/refuser", json={"motif": "Inconnu au lycée"}).status_code == 200

    espace = navigateur.get(ESPACE).json()
    assert (espace["etat"], espace["motif_refus"]) == ("refuse", "Inconnu au lycée")
    assert (espace["etablissement"]["id"], espace["etablissement_precedent"]["id"]) == (str(kara), str(lome))
    assert clubs_en_cours(en_base, prof.id) == []
    (avis,) = notifications(en_base, prof.id, "changement_etablissement_refuse")
    assert "Inconnu au lycée" in avis.message
    ((sujet, texte),) = envois
    assert "établissement" in sujet and "inscription" not in texte and "Inconnu au lycée" in texte
    (refus,) = journal(en_base, "encadreur_refuse")
    assert refus.details == {
        "motif": "Inconnu au lycée",
        "avant": {"etablissement_id": str(lome)},
        "apres": {"etablissement_id": str(kara)},
    }

    assert modifier(navigateur, etablissement_id=str(lome)).json()["etat"] == "refuse"
    renvoyee = navigateur.post(f"{ESPACE}/renvoyer").json()
    assert (renvoyee["etat"], renvoyee["etablissement_precedent"]["id"]) == ("en_attente", str(lome))
    assert clubs_en_cours(en_base, prof.id) == []

    assert equipe.post(f"{FILE}/{prof.id}/activer").status_code == 200
    assert clubs_en_cours(en_base, prof.id) == [lome]


def test_la_dre_du_nouvel_etablissement_decide(
    client: TestClient,
    prof: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    kara: UUID,
) -> None:
    changer(client, kara)
    ancienne = verificateur(client, creer_collaborateur, "verif.lome", perimetre_dre="grand-lome")
    nouvelle = verificateur(client, creer_collaborateur, "verif.kara", perimetre_dre="kara")

    assert ancienne.get(FILE).json()["total"] == 0
    assert ancienne.post(f"{FILE}/{prof.id}/activer").status_code == 404
    assert ancienne.post(f"{FILE}/{prof.id}/refuser", json={"motif": "Parti"}).status_code == 404
    assert nouvelle.get(FILE).json()["total"] == 1
    assert nouvelle.post(f"{FILE}/{prof.id}/activer").status_code == 200
    assert clubs_en_cours(en_base, prof.id) == [kara]


def test_une_decision_sur_un_profil_perime_est_refusee(
    client: TestClient, prof: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any],
    kara: UUID,
) -> None:  # fmt: skip
    navigateur = changer(client, kara)
    equipe = verificateur(client, creer_collaborateur)
    version = equipe.get(FILE).json()["demandes"][0]["version"]
    modifier(navigateur, etablissement_id=str(etablissement_de(en_base, "savanes")))

    assert equipe.post(f"{FILE}/{prof.id}/activer", json={"version": version}).status_code == 409
    assert clubs_en_cours(en_base, prof.id) == []


def test_la_fiche_de_linscrit_montre_lancien_etablissement(
    client: TestClient, prof: Utilisateur, creer_collaborateur: Callable[..., Any], lome: UUID, kara: UUID
) -> None:
    changer(client, kara)
    creer_collaborateur("gestion", droits={("inscrits", "consulter")}, double_auth=True)
    navigateur = Navigateur(client)
    connecter_admin(navigateur, "gestion")  # type: ignore[arg-type]

    fiche = navigateur.get(f"/api/admin/inscrits/{prof.id}").json()

    assert fiche["encadreur"]["etablissement_precedent"]["id"] == str(lome)
    assert fiche["historique"][0]["action"] == "encadreur_change_etablissement"


# Mot de passe oublié -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("etat", [EtatVerification.en_attente, EtatVerification.refuse])
@pytest.mark.parametrize("deja_valide", [True, False])
def test_mot_de_passe_oublie_reste_ouvert_a_un_encadrant_deja_valide(
    client: TestClient,
    prof: Utilisateur,
    en_base: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
    lome: UUID,
    etat: EtatVerification,
    deja_valide: bool,
) -> None:
    partis: list[str] = []

    async def envoyer(destinataire: str, sujet: str, texte: str, html: str | None = None) -> None:
        partis.append(destinataire)

    monkeypatch.setattr("app.comptes.oubli.envoyer", envoyer)
    en_base(
        lambda db: db.execute(
            update(Encadreur)
            .where(Encadreur.utilisateur_id == prof.id)
            .values(
                etat=etat,
                motif_refus="Non" if etat is EtatVerification.refuse else None,
                etablissement_precedent_id=lome if deja_valide else None,
            )
        )
    )

    Navigateur(client).post(OUBLI, json={"email": "prof@ecole.tg"})

    assert partis == (["prof@ecole.tg"] if deja_valide else [])


def test_le_rattachement_clos_garde_son_motif(
    client: TestClient, prof: Utilisateur, en_base: Callable[..., Any], kara: UUID
) -> None:
    changer(client, kara)

    (rattachement,) = en_base(
        lambda db: db.scalars(select(Rattachement).where(Rattachement.encadreur_id == prof.id))
    ).all()
    assert (rattachement.etat, rattachement.motif_retrait) == (
        EtatRattachement.retire,
        "Changement d'établissement.",
    )
