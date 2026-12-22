"""Effacement d'un compte (spec 063) : demande par l'intéressé avec 30 jours pour changer d'avis, effacement par la
tâche quotidienne ou par l'équipe. Partie critique : les données personnelles d'élèves mineurs (docs/TESTING.md).

Écrits avant le code. Les données personnelles disparaissent ; les contributions publiées restent, signées
« Ancien membre » ; le registre des points et le journal restent (ADR-0004, « rien ne se supprime »)."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.models import JournalAudit
from app.cartes.models import Carte
from app.certification.models import Certificat, EtatCertificat
from app.clubs.models import Adhesion, EtatAdhesion
from app.comptes import effacement
from app.comptes.models import Role, Session, StatutCompte, Utilisateur
from app.eleves.models import Eleve, FicheEleve, FicheEleveAxe, FicheEleveParcours
from app.encadreurs.models import Encadreur, EtatVerification, Fonction
from app.moderation.models import Contenu, EtatContenu
from app.notifications.models import Notification
from app.referentiel.models import Axe
from app.validations.models import TypeDemande
from app.visiteurs.models import Visiteur
from tests.commentaires import connecter, envoyer, lignes, moderateur, publics, publier_article
from tests.conftest import MOT_DE_PASSE, Navigateur, connecter_admin

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres]

EFFACEMENT = "/api/comptes/effacement"
MOI = "/api/comptes/moi"
CONNEXION = "/api/comptes/connexion"
INSCRITS = "/api/admin/inscrits"
MOTIF = "Demande écrite du parent reçue le 1er décembre."
# Spec 079 : sans « Suppressions de compte : approuver », l'équipe ouvre une demande au lieu d'effacer.
GESTION = {
    ("tableau_de_bord", "consulter"),
    ("inscrits", "consulter"),
    ("inscrits", "modifier"),
    ("suppressions", "consulter"),
    ("suppressions", "approuver"),
}


def compte(en_base: Callable[..., Any], utilisateur_id: Any) -> Utilisateur:
    return en_base(lambda db: db.get(Utilisateur, utilisateur_id, populate_existing=True))


def journal(en_base: Callable[..., Any], action: str) -> list[JournalAudit]:
    return en_base(lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action == action))).all()


def echoir(en_base: Callable[..., Any], utilisateur_id: Any) -> None:
    passe = datetime.now(UTC) - timedelta(minutes=1)
    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.id == utilisateur_id).values(effacement_prevu_le=passe)
        )
    )


def tache(en_base: Callable[..., Any]) -> int:
    effaces, echecs = en_base(effacement.effacer_les_echus)
    assert echecs == 0
    return effaces


# Spec 079 : la demande attend l'équipe. Ces tests portent sur la suite, une fois la demande validée.
_contexte: dict[str, Any] = {}


@pytest.fixture(autouse=True)
def _valider_les_suppressions(valider_demandes: Callable[..., int], en_base: Callable[..., Any]) -> None:
    _contexte.update(valider=valider_demandes, en_base=en_base)


@dataclass
class Validee:
    """La réponse vue par l'élève une fois sa demande validée : l'échéance du délai."""

    effacement_prevu_le: datetime
    status_code: int = 200

    def json(self) -> dict[str, str]:
        # Comme l'API, qui écrit l'UTC avec un « Z ».
        return {"effacement_prevu_le": self.effacement_prevu_le.isoformat().replace("+00:00", "Z")}


def demander(navigateur: Navigateur, mot_de_passe: str = MOT_DE_PASSE) -> Any:
    """Demande la suppression, puis la fait valider par un super-administrateur, qui ouvre les 30 jours."""
    reponse = navigateur.post(EFFACEMENT, json={"mot_de_passe": mot_de_passe})
    if reponse.status_code != 200 or reponse.json()["demandee_le"] is None:
        return reponse
    utilisateur_id = navigateur.get(MOI).json()["id"]
    _contexte["valider"](TypeDemande.suppression)
    prevu = compte(_contexte["en_base"], UUID(utilisateur_id)).effacement_prevu_le
    assert prevu is not None
    return Validee(prevu)


def remplir_fiche(en_base: Callable[..., Any], eleve: Utilisateur) -> None:
    async def inserer(db: AsyncSession) -> None:
        db.add(
            FicheEleve(
                utilisateur_id=eleve.id,
                annee_scolaire="2026-2027",
                numero_adhesion="CS-2026-0042",
                prefecture="Golfe",
                commune="Golfe 1",
                canton="Bè",
                date_naissance=date(2011, 3, 14),
                lieu_naissance="Lomé",
                telephone="+22890000001",
                pere_nom="Koffi Mensah",
                pere_profession="Menuisier",
                pere_telephone="+22890000002",
                mere_nom="Afi Mensah",
                mere_profession="Commerçante",
                mere_telephone="+22890000003",
                responsable_nom="Afi Mensah",
                responsable_telephone="+22890000003",
                reseaux=["autre"],
                reseau_autre="Snap Ama",
                complete_le=datetime.now(UTC),
            )
        )
        await db.flush()
        db.add(FicheEleveParcours(utilisateur_id=eleve.id, rang=1, annee="2025-2026", etablissement="CEG Bè-Kpota"))
        db.add(FicheEleveAxe(utilisateur_id=eleve.id, axe_code=await db.scalar(select(Axe.code).limit(1))))
        await db.execute(
            update(Utilisateur)
            .where(Utilisateur.id == eleve.id)
            .values(email="ama.mensah@exemple.tg", telephone="+22890000004", prenom="Ama", nom="Mensah")
        )

    en_base(inserer)


@pytest.fixture
def eleve(creer_eleve: Callable[..., Utilisateur]) -> Utilisateur:
    return creer_eleve("ama", "Ama du Golfe")


@pytest.fixture
def navigateur(client: TestClient, eleve: Utilisateur) -> Navigateur:
    return connecter(client, "ama")


@pytest.fixture
def gestionnaire(client: TestClient, creer_collaborateur: Callable[..., Any]) -> TestClient:
    creer_collaborateur("gestion", droits=GESTION, double_auth=True)
    connecter_admin(client, "gestion")
    return client


# Demande ------------------------------------------------------------------------------------------------------


def test_un_eleve_demande_leffacement_avec_son_mot_de_passe(
    navigateur: Navigateur, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    avant = datetime.now(UTC)

    reponse = demander(navigateur)

    assert reponse.status_code == 200, reponse.text
    prevu = datetime.fromisoformat(reponse.json()["effacement_prevu_le"])
    assert avant + timedelta(days=30) - timedelta(minutes=1) < prevu < avant + timedelta(days=30, minutes=1)
    utilisateur = compte(en_base, eleve.id)
    assert utilisateur.statut is StatutCompte.effacement
    # Déconnecté de tous ses appareils.
    assert en_base(lambda db: db.scalars(select(Session).where(Session.utilisateur_id == eleve.id))).all() == []
    assert navigateur.get(MOI).status_code == 401
    (entree,) = journal(en_base, "effacement_demande")
    assert entree.cible_id == str(eleve.id)


def test_un_mauvais_mot_de_passe_ne_demande_rien(
    navigateur: Navigateur, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    reponse = demander(navigateur, "pas-le-bon")

    assert reponse.status_code == 403
    assert compte(en_base, eleve.id).statut is StatutCompte.actif
    assert navigateur.get(MOI).status_code == 200


def test_le_president_passe_dabord_la_presidence(
    client: TestClient, eleve: Utilisateur, creer_club: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    creer_club(eleve)
    navigateur = connecter(client, "ama")

    reponse = demander(navigateur)

    assert reponse.status_code == 409
    assert "président" in reponse.json()["detail"]
    assert compte(en_base, eleve.id).statut is StatutCompte.actif


def test_un_collaborateur_ne_demande_pas_ici(client: TestClient, creer_collaborateur: Callable[..., Any]) -> None:
    creer_collaborateur("chef")
    connecter_admin(client, "chef")

    assert client.post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE}).status_code == 403


def test_pendant_le_delai_la_connexion_montre_lecheance_et_bloque_le_reste(
    client: TestClient, navigateur: Navigateur, en_base: Callable[..., Any]
) -> None:
    prevu = demander(navigateur).json()["effacement_prevu_le"]

    retour = connecter(client, "ama")
    moi = retour.get(MOI)

    assert moi.status_code == 200
    assert moi.json()["effacement_prevu_le"] == prevu
    # Le reste de l'espace attend sa décision.
    bloque = retour.get("/api/mes-commentaires")
    assert bloque.status_code == 403
    assert "effacé" in bloque.json()["detail"]


def test_une_seconde_demande_ne_repousse_pas_lecheance(client: TestClient, navigateur: Navigateur) -> None:
    premiere = demander(navigateur).json()["effacement_prevu_le"]
    retour = connecter(client, "ama")

    seconde = demander(retour)

    assert seconde.status_code == 200
    assert seconde.json()["effacement_prevu_le"] == premiere


def test_garder_son_compte_annule_la_demande(
    client: TestClient, navigateur: Navigateur, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    demander(navigateur)
    retour = connecter(client, "ama")

    reponse = retour.delete(EFFACEMENT)

    assert reponse.status_code == 204
    utilisateur = compte(en_base, eleve.id)
    assert (utilisateur.statut, utilisateur.effacement_prevu_le) == (StatutCompte.actif, None)
    assert retour.get("/api/mes-commentaires").status_code == 200
    assert retour.get(MOI).json()["effacement_prevu_le"] is None
    assert len(journal(en_base, "effacement_annule")) == 1
    # Une tâche qui passe après ne l'efface pas.
    assert tache(en_base) == 0


def test_garder_un_compte_sans_demande_repond_409(navigateur: Navigateur) -> None:
    assert navigateur.delete(EFFACEMENT).status_code == 409


def test_pendant_le_delai_leleve_ne_compte_plus_dans_son_club(
    navigateur: Navigateur, eleve: Utilisateur, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.clubs import affiliations

    appels: list[tuple[Any, str]] = []
    original = affiliations.recalculer_clubs_du_membre

    async def espion(db: Any, utilisateur_id: Any, cause: str, par: Any) -> None:
        appels.append((utilisateur_id, cause))
        await original(db, utilisateur_id, cause, par)

    monkeypatch.setattr(effacement, "recalculer_clubs_du_membre", espion)

    demander(navigateur)

    assert appels == [(eleve.id, "effacement_demande")]


# Effacement par la tâche quotidienne --------------------------------------------------------------------------


def test_la_tache_efface_les_donnees_personnelles_dun_eleve(
    client: TestClient, eleve: Utilisateur, navigateur: Navigateur, en_base: Callable[..., Any]
) -> None:
    remplir_fiche(en_base, eleve)
    demander(navigateur)
    echoir(en_base, eleve.id)

    assert tache(en_base) == 1

    utilisateur = compte(en_base, eleve.id)
    assert utilisateur.statut is StatutCompte.efface
    assert utilisateur.efface_le is not None
    assert utilisateur.effacement_prevu_le is None
    assert (utilisateur.prenom, utilisateur.nom) == ("Ancien", "membre")
    assert (utilisateur.email, utilisateur.telephone) == (None, None)
    assert utilisateur.identifiant != "ama"
    profil = en_base(lambda db: db.get(Eleve, eleve.id, populate_existing=True))
    assert profil.pseudonyme == "Ancien membre"
    fiche = en_base(lambda db: db.get(FicheEleve, eleve.id, populate_existing=True))
    for champ in (
        "numero_adhesion", "prefecture", "commune", "canton", "sexe", "date_naissance", "lieu_naissance", "telephone",
        "pere_nom", "pere_profession", "pere_telephone", "mere_nom", "mere_profession", "mere_telephone",
        "responsable_nom", "responsable_telephone", "reseau_autre",
    ):  # fmt: skip
        assert getattr(fiche, champ) is None, champ
    assert fiche.reseaux == []
    for table in (FicheEleveParcours, FicheEleveAxe):
        assert en_base(lambda db, t=table: db.scalars(select(t).where(t.utilisateur_id == eleve.id))).all() == []
    # Aucune trace des valeurs d'origine dans les colonnes de l'utilisateur, de l'élève et de la fiche.
    texte = str([vars(utilisateur), vars(profil), vars(fiche)])
    for valeur in ("Ama du Golfe", "Mensah", "ama.mensah", "+2289000", "Lomé", "Snap Ama", "CS-2026-0042"):
        assert valeur not in texte, valeur


def test_un_compte_efface_ne_se_connecte_plus_et_libere_ses_noms(
    client: TestClient,
    eleve: Utilisateur,
    navigateur: Navigateur,
    en_base: Callable[..., Any],
    creer_eleve: Callable[..., Utilisateur],
) -> None:
    demander(navigateur)
    echoir(en_base, eleve.id)
    tache(en_base)

    reponse = client.post(CONNEXION, json={"identifiant": "ama", "mot_de_passe": MOT_DE_PASSE})

    assert reponse.status_code == 401
    assert reponse.json()["detail"] == "Identifiant ou mot de passe incorrect"
    # L'identifiant et le pseudonyme redeviennent libres.
    creer_eleve("ama", "Ama du Golfe")


def test_la_tache_est_idempotente_et_ne_touche_pas_aux_demandes_en_cours(
    client: TestClient,
    eleve: Utilisateur,
    navigateur: Navigateur,
    en_base: Callable[..., Any],
    creer_eleve: Callable[..., Utilisateur],
) -> None:
    creer_eleve("kofi", "Kofi des Plateaux")
    demander(navigateur)
    demander(connecter(client, "kofi"))
    echoir(en_base, eleve.id)

    assert tache(en_base) == 1
    assert tache(en_base) == 0
    kofi = en_base(lambda db: db.scalar(select(Utilisateur).where(Utilisateur.identifiant == "kofi")))
    assert kofi.statut is StatutCompte.effacement


def test_leffacement_ferme_les_affiliations_et_efface_sessions_et_notifications(
    eleve: Utilisateur, navigateur: Navigateur, en_base: Callable[..., Any]
) -> None:
    async def notifier(db: AsyncSession) -> None:
        db.add(Notification(utilisateur_id=eleve.id, type="test", titre="Bonjour Ama", lien="/mon-espace"))

    en_base(notifier)
    demander(navigateur)
    echoir(en_base, eleve.id)
    tache(en_base)

    adhesions = en_base(lambda db: db.scalars(select(Adhesion).where(Adhesion.eleve_id == eleve.id))).all()
    assert adhesions and all(a.etat is EtatAdhesion.retiree for a in adhesions)
    assert (
        en_base(lambda db: db.scalars(select(Notification).where(Notification.utilisateur_id == eleve.id))).all() == []
    )
    assert en_base(lambda db: db.scalars(select(Session).where(Session.utilisateur_id == eleve.id))).all() == []
    (entree,) = journal(en_base, "compte_efface")
    assert entree.details["par"] == "tache"
    assert "Ama" not in str(entree.details)


def test_un_encadreur_et_un_visiteur_sont_effaces_aussi(
    client: TestClient,
    creer_encadreur: Callable[..., Utilisateur],
    creer_utilisateur: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
) -> None:
    encadreur = creer_encadreur("prof")
    en_base(
        lambda db: db.execute(
            update(Encadreur)
            .where(Encadreur.utilisateur_id == encadreur.id)
            .values(
                fonction=Fonction.autre, fonction_precision="Infirmier scolaire", discipline="SVT", commune="Golfe 4"
            )
        )
    )
    visiteur = creer_utilisateur(
        "v.curieux", Role.visiteur, email="awa@exemple.tg", email_confirme_le=datetime.now(UTC)
    )

    async def profil_visiteur(db: AsyncSession) -> None:
        db.add(Visiteur(utilisateur_id=visiteur.id, ville="Kpalimé", statut="Parent", charte_version="test"))

    en_base(profil_visiteur)
    for identifiant, utilisateur in (("prof", encadreur), ("v.curieux", visiteur)):
        assert demander(connecter(client, identifiant)).status_code == 200
        echoir(en_base, utilisateur.id)

    assert tache(en_base) == 2

    profil = en_base(lambda db: db.get(Encadreur, encadreur.id, populate_existing=True))
    assert (profil.fonction_precision, profil.discipline, profil.commune) == ("Non précisée", None, None)
    fiche = en_base(lambda db: db.get(Visiteur, visiteur.id, populate_existing=True))
    assert (fiche.ville, fiche.statut, fiche.region, fiche.sexe) == ("", None, None, None)
    for utilisateur in (encadreur, visiteur):
        effacee = compte(en_base, utilisateur.id)
        assert (effacee.statut, effacee.email) == (StatutCompte.efface, None)


def test_un_encadrant_refuse_apres_un_changement_detablissement_est_efface(
    client: TestClient, creer_encadreur: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    """Spec 077 : un refus garde toujours un motif (contrainte de la table) ; le texte de l'équipe disparaît."""
    encadreur = creer_encadreur("prof")
    en_base(
        lambda db: db.execute(
            update(Encadreur)
            .where(Encadreur.utilisateur_id == encadreur.id)
            .values(
                etat=EtatVerification.refuse,
                motif_refus="Inconnu au lycée",
                etablissement_precedent_id=Encadreur.etablissement_id,
            )
        )
    )
    assert demander(connecter(client, "prof")).status_code == 200
    echoir(en_base, encadreur.id)

    assert tache(en_base) == 1

    profil = en_base(lambda db: db.get(Encadreur, encadreur.id, populate_existing=True))
    assert (profil.motif_refus, profil.etablissement_precedent_id) == ("Compte effacé", None)
    assert compte(en_base, encadreur.id).statut == StatutCompte.efface


# Ce qui reste, sans nom ---------------------------------------------------------------------------------------


def test_les_contributions_restent_signees_ancien_membre_et_les_points_restent(
    client: TestClient,
    eleve: Utilisateur,
    creer_eleve: Callable[..., Utilisateur],
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    creer_eleve("redacteur", "Kofi des Plateaux")
    admin = moderateur(client, creer_collaborateur)
    adresse = publier_article(connecter(client, "redacteur"), admin)
    navigateur = connecter(client, "ama")
    envoyer(navigateur, adresse, "Bravo au club !")
    points_avant = len(lignes(en_base, eleve.id))
    demander(navigateur)
    echoir(en_base, eleve.id)
    tache(en_base)

    (commentaire,) = publics(client, adresse).json()["commentaires"]

    assert commentaire["texte"] == "Bravo au club !"
    assert commentaire["signature"] == {"profil": "ancien_membre", "nom": "Ancien membre", "club": None,
                                        "fonction": None}  # fmt: skip
    assert len(lignes(en_base, eleve.id)) == points_avant > 0
    assert journal(en_base, "effacement_demande")


def test_la_carte_dun_compte_efface_nest_plus_valide(
    client: TestClient, eleve: Utilisateur, navigateur: Navigateur, en_base: Callable[..., Any]
) -> None:
    code = en_base(lambda db: db.scalar(select(Carte.code).where(Carte.utilisateur_id == eleve.id)))
    demander(navigateur)
    echoir(en_base, eleve.id)
    tache(en_base)

    reponse = client.get(f"/api/cartes/verification/{code}")

    assert reponse.status_code == 200
    assert reponse.json()["valide"] is False
    assert "Ama" not in reponse.text


def test_le_certificat_dun_compte_efface_nest_plus_valide(
    client: TestClient, eleve: Utilisateur, navigateur: Navigateur, en_base: Callable[..., Any]
) -> None:
    async def delivrer(db: AsyncSession) -> None:
        db.add(
            Certificat(
                numero="GI-ABCD-EFGH-JKMN",
                utilisateur_id=eleve.id,
                role="eleve",
                titulaire_prenom="Ama",
                titulaire_nom="Mensah",
                etat=EtatCertificat.valide,
                delivre_le=datetime.now(UTC),
            )
        )

    en_base(delivrer)
    demander(navigateur)
    echoir(en_base, eleve.id)
    tache(en_base)

    reponse = client.get("/api/certificats/GI-ABCD-EFGH-JKMN")

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["etat"] == "revoque"
    for valeur in ("Ama", "Mensah"):
        assert valeur not in reponse.text
    certificat = en_base(lambda db: db.scalar(select(Certificat).where(Certificat.numero == "GI-ABCD-EFGH-JKMN")))
    assert "Mensah" not in (certificat.titulaire_prenom, certificat.titulaire_nom)


# Effacement par l'équipe ---------------------------------------------------------------------------------------


def test_lequipe_efface_un_compte_sur_demande_ecrite(
    gestionnaire: TestClient, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    reponse = gestionnaire.post(f"{INSCRITS}/{eleve.id}/effacer", json={"motif": MOTIF})

    assert reponse.status_code == 200, reponse.text
    assert reponse.json() == {"efface": True}
    assert compte(en_base, eleve.id).statut is StatutCompte.efface
    (entree,) = journal(en_base, "compte_efface")
    assert entree.details == {"par": "equipe", "motif": MOTIF}


def test_lequipe_accelere_une_demande_en_cours(
    client: TestClient, navigateur: Navigateur, eleve: Utilisateur, en_base: Callable[..., Any],
    creer_collaborateur: Callable[..., Any],
) -> None:  # fmt: skip
    demander(navigateur)
    creer_collaborateur("gestion", droits=GESTION, double_auth=True)
    connecter_admin(client, "gestion")

    assert client.post(f"{INSCRITS}/{eleve.id}/effacer", json={"motif": MOTIF}).json() == {"efface": True}
    assert compte(en_base, eleve.id).statut is StatutCompte.efface


def test_lequipe_efface_un_compte_suspendu(
    gestionnaire: TestClient, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.id == eleve.id).values(statut=StatutCompte.suspendu)
        )
    )

    assert gestionnaire.post(f"{INSCRITS}/{eleve.id}/effacer", json={"motif": MOTIF}).json() == {"efface": True}


@pytest.mark.parametrize(
    ("cas", "attendu"),
    [("motif_court", 422), ("collaborateur", 422), ("deja_efface", 409), ("inconnu", 404), ("president", 409)],
)
def test_les_refus_de_lequipe(
    cas: str,
    attendu: int,
    gestionnaire: TestClient,
    eleve: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    creer_club: Callable[..., Any],
) -> None:
    cible: Any = eleve.id
    motif = MOTIF
    if cas == "motif_court":
        motif = "Court"
    elif cas == "collaborateur":
        cible = creer_collaborateur("autre").id
    elif cas == "deja_efface":
        gestionnaire.post(f"{INSCRITS}/{eleve.id}/effacer", json={"motif": MOTIF})
    elif cas == "inconnu":
        cible = "0190c2a4-0000-7000-8000-000000000000"
    elif cas == "president":
        creer_club(eleve)

    assert gestionnaire.post(f"{INSCRITS}/{cible}/effacer", json={"motif": motif}).status_code == attendu


def test_sans_le_droit_ou_hors_du_national_lequipe_nefface_pas(
    client: TestClient, eleve: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    creer_collaborateur("lecteur", droits={("inscrits", "consulter")}, double_auth=True)
    connecter_admin(client, "lecteur")
    assert client.post(f"{INSCRITS}/{eleve.id}/effacer", json={"motif": MOTIF}).status_code == 403

    client.post("/api/comptes/deconnexion")
    creer_collaborateur("regional", droits=GESTION, perimetre_dre="grand-lome", double_auth=True)
    connecter_admin(client, "regional")
    assert client.post(f"{INSCRITS}/{eleve.id}/effacer", json={"motif": MOTIF}).status_code == 403
    assert compte(en_base, eleve.id).statut is StatutCompte.actif


# Après relecture -----------------------------------------------------------------------------------------------


def test_un_article_publie_dont_une_modification_attend_reste_en_ligne(
    client: TestClient,
    eleve: Utilisateur,
    navigateur: Navigateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    admin = moderateur(client, creer_collaborateur)
    adresse = publier_article(navigateur, admin)
    article_id = en_base(lambda db: db.scalar(select(Contenu.id).where(Contenu.auteur_id == eleve.id)))
    actuel = navigateur.get(f"/api/mes-articles/{article_id}").json()
    champs = {k: actuel["champs"][k] for k in ("titre", "chapo", "texte", "axe_code")} | {"afficher_club": True}
    modifie = navigateur.patch(
        f"/api/mes-articles/{article_id}", json=champs | {"titre": "Titre modifié", "version": actuel["version"]}
    ).json()
    soumis = navigateur.post(f"/api/mes-articles/{article_id}/soumettre", json={"version": modifie["version"]})
    assert soumis.status_code == 200, soumis.text

    demander(navigateur)
    echoir(en_base, eleve.id)
    tache(en_base)

    public = client.get(f"/api/articles/{adresse}")
    assert public.status_code == 200, public.text
    assert public.json()["titre"] == "Le lavage des mains au lycée"
    assert public.json()["signature"]["nom"] == "Ancien membre"
    article = en_base(lambda db: db.get(Contenu, article_id, populate_existing=True))
    assert (article.etat, article.version_travail_id) == (EtatContenu.publie, None)


def test_pendant_le_delai_un_article_nest_plus_signe_du_pseudonyme(
    client: TestClient, navigateur: Navigateur, creer_collaborateur: Callable[..., Any]
) -> None:
    adresse = publier_article(navigateur, moderateur(client, creer_collaborateur))
    demander(navigateur)

    signature = client.get(f"/api/articles/{adresse}").json()["signature"]

    assert (signature["nom"], signature["club"]) == ("Ancien membre", None)


@pytest.mark.parametrize("action", ["suspendre", "reactiver"])
def test_lequipe_ne_ressuscite_pas_un_compte_efface(
    action: str, gestionnaire: TestClient, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    gestionnaire.post(f"{INSCRITS}/{eleve.id}/effacer", json={"motif": MOTIF})

    reponse = gestionnaire.post(f"{INSCRITS}/{eleve.id}/{action}", json={"motif": MOTIF})

    assert reponse.status_code == 409
    assert compte(en_base, eleve.id).statut is StatutCompte.efface


def test_lequipe_ne_modifie_plus_un_compte_efface(
    gestionnaire: TestClient, eleve: Utilisateur, en_base: Callable[..., Any]
) -> None:
    gestionnaire.post(f"{INSCRITS}/{eleve.id}/effacer", json={"motif": MOTIF})

    assert gestionnaire.post(f"{INSCRITS}/{eleve.id}/mot-de-passe", json={"motif": MOTIF}).status_code == 409
    assert compte(en_base, eleve.id).prenom == "Ancien"


def test_un_compte_en_delai_ne_se_suspend_pas(
    client: TestClient, navigateur: Navigateur, eleve: Utilisateur, creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:  # fmt: skip
    demander(navigateur)
    creer_collaborateur("gestion", droits=GESTION, double_auth=True)
    connecter_admin(client, "gestion")

    assert client.post(f"{INSCRITS}/{eleve.id}/suspendre", json={"motif": MOTIF}).status_code == 409
    assert compte(en_base, eleve.id).statut is StatutCompte.effacement


def test_un_echec_narrete_pas_la_tache(
    client: TestClient,
    eleve: Utilisateur,
    navigateur: Navigateur,
    en_base: Callable[..., Any],
    creer_eleve: Callable[..., Utilisateur],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kofi = creer_eleve("kofi", "Kofi des Plateaux")
    demander(navigateur)
    demander(connecter(client, "kofi"))
    echoir(en_base, eleve.id)
    echoir(en_base, kofi.id)
    original = effacement.effacer

    async def capricieux(db: AsyncSession, utilisateur_id: Any, **options: Any) -> None:
        if utilisateur_id == eleve.id:
            raise RuntimeError("panne")
        await original(db, utilisateur_id, **options)

    monkeypatch.setattr(effacement, "effacer", capricieux)

    assert en_base(effacement.effacer_les_echus) == (1, 1)
    assert compte(en_base, kofi.id).statut is StatutCompte.efface
    assert compte(en_base, eleve.id).statut is StatutCompte.effacement


def test_la_demande_limite_les_essais_de_mot_de_passe(navigateur: Navigateur, en_base: Callable[..., Any]) -> None:
    codes = [demander(navigateur, "pas-le-bon").status_code for _ in range(7)]

    assert codes[0] == 403
    assert codes[-1] == 429
    assert demander(navigateur).status_code == 429
