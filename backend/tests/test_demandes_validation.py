"""Demandes de validation (spec 079, lot 2) : suppression de compte, retrait d'affiliation et changement d'établissement
n'ont d'effet qu'après la décision d'une personne habilitée. Partie critique : droits, données d'élèves mineurs et
classement (docs/TESTING.md)."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.clubs.models import Adhesion, EtatAdhesion
from app.comptes.models import StatutCompte, Utilisateur
from app.eleves.models import Eleve
from app.notifications.models import Notification
from app.points.models import EtatPlace, PlaceClassement, Semestre
from app.referentiel.models import Etablissement, StatutEtablissement
from app.validations.models import DemandeValidation, EtatDemande, TypeDemande
from tests.conftest import MOT_DE_PASSE, Navigateur, connecter_admin, etablissement_de
from tests.espace_club import connecter
from tests.test_classements import classement, point, semestre  # noqa: F401
from tests.test_places_classement import retenir

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres("actif")]

DEMANDES = "/api/admin/demandes"
EFFACEMENT = "/api/comptes/effacement"
MOI = "/api/comptes/moi"
ELEVE = "/api/eleves/moi"
INSCRITS = "/api/admin/inscrits"
TABLEAU = {("tableau_de_bord", "consulter")}
SUPPRESSIONS = TABLEAU | {("suppressions", "consulter"), ("suppressions", "approuver")}
RETRAITS = TABLEAU | {("retraits", "consulter"), ("retraits", "approuver")}
MOTIF = "Demande écrite du parent reçue le 1er décembre."


def equipe(client: TestClient, creer_collaborateur: Callable[..., Any], identifiant: str, **options: Any) -> Navigateur:
    creer_collaborateur(identifiant, double_auth=True, **options)
    navigateur = Navigateur(client)
    connecter_admin(navigateur, identifiant)  # type: ignore[arg-type]
    return navigateur


def file(navigateur: Navigateur, nom: str = "suppressions", **params: Any) -> list[dict[str, Any]]:
    reponse = navigateur.get(DEMANDES, params={"file": nom, **params})
    assert reponse.status_code == 200, reponse.text
    return reponse.json()["elements"]


def decider(navigateur: Navigateur, demande: dict[str, Any], valider: bool = True, **corps: Any) -> Any:
    return navigateur.post(
        f"{DEMANDES}/{demande['id']}/decision", json={"valider": valider, "version": demande["version"], **corps}
    )


def compte(en_base: Callable[..., Any], utilisateur_id: UUID) -> Utilisateur:
    return en_base(lambda db: db.get(Utilisateur, utilisateur_id, populate_existing=True))


def adhesions(en_base: Callable[..., Any], eleve_id: UUID) -> list[EtatAdhesion]:
    lignes = en_base(lambda db: db.scalars(select(Adhesion.etat).where(Adhesion.eleve_id == eleve_id)))
    return sorted(lignes.all())


def demandes(en_base: Callable[..., Any]) -> list[DemandeValidation]:
    return en_base(lambda db: db.scalars(select(DemandeValidation).order_by(DemandeValidation.cree_le))).all()


def notes(en_base: Callable[..., Any], utilisateur_id: UUID) -> list[str]:
    lignes = en_base(lambda db: db.scalars(select(Notification).where(Notification.utilisateur_id == utilisateur_id)))
    return [f"{n.titre} {n.message}" for n in lignes]


@pytest.fixture
def ama(creer_eleve: Callable[..., Utilisateur]) -> Utilisateur:
    return creer_eleve("ama", "Ama du Golfe", prenom="Ama", nom="Mensah")


# Suppression de compte ---------------------------------------------------------------------------------------------


def test_une_demande_de_suppression_ne_change_rien_avant_la_decision(
    client: TestClient, ama: Utilisateur, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any]
) -> None:
    navigateur = connecter(client, "ama")

    reponse = navigateur.post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["effacement_prevu_le"] is None
    demandee_le = reponse.json()["demandee_le"]
    # Compte, sessions et club inchangés ; une seconde demande renvoie la première.
    assert compte(en_base, ama.id).statut is StatutCompte.actif
    assert navigateur.get(MOI).json()["suppression_demandee_le"] == demandee_le
    assert adhesions(en_base, ama.id) == [EtatAdhesion.active]
    assert navigateur.post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE}).json()["demandee_le"] == demandee_le

    lecteur = equipe(client, creer_collaborateur, "suppressions", droits=SUPPRESSIONS)
    (demande,) = file(lecteur)
    assert (demande["type"], demande["prenom"], demande["nom"], demande["par"], demande["dre_code"]) == (
        "suppression",
        "Ama",
        "Mensah",
        "soi",
        "grand-lome",
    )

    # Refusée : le motif est obligatoire, et il est envoyé au membre, dont le compte reste ouvert.
    assert decider(lecteur, demande, False).status_code == 422
    assert decider(lecteur, demande, False, motif="Écris-nous d'abord.").status_code == 200, demande
    assert compte(en_base, ama.id).statut is StatutCompte.actif
    assert any("Écris-nous d'abord." in note for note in notes(en_base, ama.id))
    assert navigateur.get(MOI).json()["suppression_demandee_le"] is None

    # Une nouvelle demande, validée : les 30 jours commencent et le membre est déconnecté.
    avant = datetime.now(UTC)
    navigateur.post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    (demande,) = file(lecteur)
    assert decider(lecteur, demande).status_code == 200
    apres = compte(en_base, ama.id)
    assert apres.statut is StatutCompte.effacement
    assert apres.effacement_prevu_le is not None
    assert avant + timedelta(days=29, hours=23) < apres.effacement_prevu_le < avant + timedelta(days=30, minutes=1)
    assert navigateur.get(MOI).status_code == 401
    assert file(lecteur) == []
    assert [d.etat for d in demandes(en_base)] == [EtatDemande.refusee, EtatDemande.validee]


def test_le_membre_retire_sa_demande(client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    navigateur = connecter(client, "ama")
    navigateur.post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})

    assert navigateur.delete(EFFACEMENT).status_code == 204

    assert [d.etat for d in demandes(en_base)] == [EtatDemande.annulee]
    assert navigateur.get(MOI).json()["suppression_demandee_le"] is None
    assert navigateur.delete(EFFACEMENT).status_code == 409


def test_une_suppression_validee_ne_leve_pas_une_suspension(
    client: TestClient, ama: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    connecter(client, "ama").post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    # Suspendu pour un abus avant la décision : la suppression validée, puis gardée, le laisse suspendu.
    en_base(
        lambda db: db.execute(update(Utilisateur).where(Utilisateur.id == ama.id).values(statut=StatutCompte.suspendu))
    )
    lecteur = equipe(client, creer_collaborateur, "suppressions", droits=SUPPRESSIONS)
    (demande,) = file(lecteur)
    assert decider(lecteur, demande).status_code == 200
    assert compte(en_base, ama.id).statut is StatutCompte.effacement

    navigateur = connecter(client, "ama")
    assert navigateur.delete(EFFACEMENT).status_code == 204

    assert compte(en_base, ama.id).statut is StatutCompte.suspendu
    assert navigateur.get(MOI).status_code == 401


def test_la_demande_de_l_equipe_ne_se_retire_pas_depuis_l_espace(
    client: TestClient, ama: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    gestion = TABLEAU | {("inscrits", "consulter"), ("inscrits", "modifier")}
    equipe(client, creer_collaborateur, "gestion", droits=gestion).post(
        f"{INSCRITS}/{ama.id}/effacer", json={"motif": MOTIF}
    )
    navigateur = connecter(client, "ama")

    # Le membre ne la voit pas comme la sienne et ne peut pas la retirer.
    assert navigateur.get(MOI).json()["suppression_demandee_le"] is None
    reponse = navigateur.delete(EFFACEMENT)
    assert reponse.status_code == 409
    assert "équipe" in reponse.json()["detail"]

    # S'il la demande lui-même, elle devient la sienne.
    navigateur.post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    (demande,) = demandes(en_base)
    assert (demande.par, demande.demandeur_id, demande.etat) == ("soi", ama.id, EtatDemande.en_cours)
    assert navigateur.get(MOI).json()["suppression_demandee_le"] is not None


def test_seul_l_auteur_annule_la_demande_d_effacement_de_l_equipe(
    client: TestClient, ama: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    gestion = TABLEAU | {("inscrits", "consulter"), ("inscrits", "modifier")}
    auteur = equipe(client, creer_collaborateur, "gestion", droits=gestion)
    auteur.post(f"{INSCRITS}/{ama.id}/effacer", json={"motif": MOTIF})
    assert auteur.get(f"{INSCRITS}/{ama.id}").json()["suppression_demandee_le"] is not None
    autre = equipe(client, creer_collaborateur, "autre", droits=gestion)
    assert autre.delete(f"{INSCRITS}/{ama.id}/effacement").status_code == 403

    reponse = auteur.delete(f"{INSCRITS}/{ama.id}/effacement")
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["suppression_demandee_le"] is None
    assert [d.etat for d in demandes(en_base)] == [EtatDemande.annulee]
    assert auteur.delete(f"{INSCRITS}/{ama.id}/effacement").status_code == 409
    assert compte(en_base, ama.id).statut is StatutCompte.actif


def test_deux_decisions_simultanees_la_seconde_est_refusee(
    client: TestClient, ama: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    connecter(client, "ama").post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    lecteur = equipe(client, creer_collaborateur, "suppressions", droits=SUPPRESSIONS)
    (demande,) = file(lecteur)

    assert decider(lecteur, demande).status_code == 200
    reponse = decider(lecteur, demande, False, motif="Trop tard.")

    assert reponse.status_code == 409
    assert "déjà été traitée" in reponse.json()["detail"]
    assert compte(en_base, ama.id).statut is StatutCompte.effacement


def test_sans_le_droit_de_valider_l_equipe_ouvre_une_demande_de_suppression(
    client: TestClient, ama: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    gestion = TABLEAU | {("inscrits", "consulter"), ("inscrits", "modifier")}
    navigateur = equipe(client, creer_collaborateur, "gestion", droits=gestion)

    reponse = navigateur.post(f"{INSCRITS}/{ama.id}/effacer", json={"motif": MOTIF})

    assert reponse.status_code == 200, reponse.text
    assert reponse.json() == {"efface": False}
    assert compte(en_base, ama.id).statut is StatutCompte.actif
    (demande,) = demandes(en_base)
    assert (demande.type, demande.par, demande.motif) == (TypeDemande.suppression, "equipe", MOTIF)

    # Avec le droit de valider, l'effacement est immédiat, et la demande en cours n'a plus d'objet.
    habilite = equipe(client, creer_collaborateur, "habilite", droits=gestion | SUPPRESSIONS)
    assert habilite.post(f"{INSCRITS}/{ama.id}/effacer", json={"motif": MOTIF}).json() == {"efface": True}
    assert compte(en_base, ama.id).statut is StatutCompte.efface
    assert [d.etat for d in demandes(en_base)] == [EtatDemande.caduque]


def test_les_droits_et_le_perimetre_des_demandes(
    client: TestClient,
    ama: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    connecter(client, "ama").post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    national = equipe(client, creer_collaborateur, "national", droits=SUPPRESSIONS)
    (demande,) = file(national)

    # Hors de sa DRE, la demande n'existe pas ; avec la lecture seule, la décision est refusée.
    kara = equipe(client, creer_collaborateur, "kara", droits=SUPPRESSIONS, perimetre_dre="kara")
    assert file(kara) == []
    assert decider(kara, demande).status_code == 404
    lecture = TABLEAU | {("suppressions", "consulter")}
    lecteur = equipe(client, creer_collaborateur, "lecteur", droits=lecture, perimetre_dre="grand-lome")
    assert [d["id"] for d in file(lecteur)] == [demande["id"]]
    assert lecteur.get(DEMANDES, params={"file": "suppressions"}).json()["peut_decider"] is False
    assert decider(lecteur, demande).status_code == 403
    # Les départs ne se lisent pas avec ce droit-là, et sans aucun des deux, l'écran est refusé.
    assert file(lecteur, "departs") == []
    rien = equipe(client, creer_collaborateur, "rien", droits=TABLEAU)
    assert rien.get(DEMANDES).status_code == 403
    assert compte(en_base, ama.id).statut is StatutCompte.actif


def test_le_compte_des_demandes_et_celles_en_retard(
    client: TestClient, ama: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    connecter(client, "ama").post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    lecteur = equipe(client, creer_collaborateur, "suppressions", droits=SUPPRESSIONS)
    assert lecteur.get(f"{DEMANDES}/compte").json() == {"en_cours": 1, "en_retard": 0}
    # La pastille du menu : le classement reste au super-administrateur.
    moi = lecteur.get("/api/admin/moi").json()
    assert (moi["demandes_a_decider"], moi["classement_a_valider"]) == (1, None)

    il_y_a_8_jours = datetime.now(UTC) - timedelta(days=8)
    en_base(lambda db: db.execute(update(DemandeValidation).values(cree_le=il_y_a_8_jours)))

    assert lecteur.get(f"{DEMANDES}/compte").json() == {"en_cours": 1, "en_retard": 1}
    assert file(lecteur)[0]["en_retard"] is True


# Changement d'établissement ---------------------------------------------------------------------------------------


def test_un_eleve_membre_garde_son_etablissement_jusqu_a_la_validation(
    client: TestClient, ama: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    navigateur = connecter(client, "ama")
    profil = navigateur.get(ELEVE).json()
    avant = profil["etablissement"]["id"]
    ailleurs = str(etablissement_de(en_base, "kara"))

    reponse = navigateur.patch(
        ELEVE, json={"version": profil["version"], "etablissement_id": ailleurs, "classe": "1re"}
    )

    # Le reste du profil s'enregistre tout de suite ; l'établissement attend.
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["classe"] == "1re"
    assert reponse.json()["etablissement"]["id"] == avant
    assert reponse.json()["etablissement_demande"]["id"] == ailleurs
    assert adhesions(en_base, ama.id) == [EtatAdhesion.active]

    # La DRE qui décide est celle de l'établissement actuel de l'élève.
    kara = equipe(client, creer_collaborateur, "kara", droits=RETRAITS, perimetre_dre="kara")
    assert file(kara, "departs") == []
    lome = equipe(client, creer_collaborateur, "lome", droits=RETRAITS, perimetre_dre="grand-lome")
    (demande,) = file(lome, "departs")
    assert (demande["type"], demande["etablissement_demande"]) == (
        "changement_etablissement",
        reponse.json()["etablissement_demande"]["nom"],
    )
    assert decider(lome, demande).status_code == 200, demande

    eleve = en_base(lambda db: db.get(Eleve, ama.id, populate_existing=True))
    assert str(eleve.etablissement_id) == ailleurs
    assert adhesions(en_base, ama.id) == [EtatAdhesion.en_attente_validation, EtatAdhesion.retiree]
    assert navigateur.get(ELEVE).json()["etablissement_demande"] is None
    assert any("changement d'établissement est accepté" in note for note in notes(en_base, ama.id))


def test_un_etablissement_desactive_pendant_l_attente_se_refuse(
    client: TestClient, ama: Utilisateur, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    navigateur = connecter(client, "ama")
    profil = navigateur.get(ELEVE).json()
    ailleurs = etablissement_de(en_base, "kara")
    navigateur.patch(ELEVE, json={"version": profil["version"], "etablissement_id": str(ailleurs)})
    en_base(
        lambda db: db.execute(
            update(Etablissement).where(Etablissement.id == ailleurs).values(statut=StatutEtablissement.inactif)
        )
    )
    lome = equipe(client, creer_collaborateur, "lome", droits=RETRAITS, perimetre_dre="grand-lome")
    (demande,) = file(lome, "departs")

    reponse = decider(lome, demande)

    # Rien n'a changé : la demande attend toujours, et le refus reste possible.
    assert reponse.status_code == 409
    assert "plus actif" in reponse.json()["detail"]
    assert adhesions(en_base, ama.id) == [EtatAdhesion.active]
    assert decider(lome, demande, False, motif="Établissement fermé.").status_code == 200
    assert [d.etat for d in demandes(en_base)] == [EtatDemande.refusee]


def test_devenu_president_pendant_l_attente_la_suppression_ne_passe_pas(
    client: TestClient,
    ama: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    creer_club: Callable[..., Any],
    en_base: Callable[..., Any],
) -> None:
    connecter(client, "ama").post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    creer_club(ama)
    lecteur = equipe(client, creer_collaborateur, "suppressions", droits=SUPPRESSIONS)
    (demande,) = file(lecteur)

    reponse = decider(lecteur, demande)

    assert reponse.status_code == 409
    assert "président" in reponse.json()["detail"]
    assert compte(en_base, ama.id).statut is StatutCompte.actif
    assert [d.etat for d in demandes(en_base)] == [EtatDemande.en_cours]


def test_revenir_a_son_etablissement_retire_la_demande(
    client: TestClient, ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    navigateur = connecter(client, "ama")
    profil = navigateur.get(ELEVE).json()
    avant = profil["etablissement"]["id"]
    navigateur.patch(
        ELEVE, json={"version": profil["version"], "etablissement_id": str(etablissement_de(en_base, "kara"))}
    )

    reponse = navigateur.patch(ELEVE, json={"version": profil["version"], "etablissement_id": avant})

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["etablissement_demande"] is None
    assert [d.etat for d in demandes(en_base)] == [EtatDemande.annulee]


def test_une_suppression_validee_ferme_le_changement_en_cours(
    client: TestClient, ama: Utilisateur, en_base: Callable[..., Any], valider_demandes: Callable[..., int]
) -> None:
    navigateur = connecter(client, "ama")
    profil = navigateur.get(ELEVE).json()
    navigateur.patch(
        ELEVE, json={"version": profil["version"], "etablissement_id": str(etablissement_de(en_base, "kara"))}
    )
    navigateur.post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})

    assert valider_demandes(TypeDemande.suppression) == 1

    etats = {d.type: d.etat for d in demandes(en_base)}
    assert etats[TypeDemande.changement_etablissement] is EtatDemande.caduque
    assert etats[TypeDemande.suppression] is EtatDemande.validee


# Sortie du classement dans le même geste --------------------------------------------------------------------------


def test_le_super_administrateur_sort_aussi_du_classement(
    client: TestClient,
    ama: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    semestre: Semestre,  # noqa: F811
) -> None:
    point(en_base, ama.id, 100, "ama", semestre_id=semestre.id)
    retenir(en_base, ama.id)
    connecter(client, "ama").post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    chef = equipe(client, creer_collaborateur, "chef", super_admin=True)
    (demande,) = file(chef)

    # Validée par un collaborateur habilité, la suppression laisse la place : la sortie attend un super-administrateur.
    assert decider(chef, demande, sortir_du_classement=True).status_code == 200

    place = en_base(lambda db: db.scalar(select(PlaceClassement).where(PlaceClassement.utilisateur_id == ama.id)))
    assert place.etat is EtatPlace.liberee
    assert "Ama du Golfe" not in [ligne.nom for ligne in classement(en_base).lignes]
    sortie = next(d for d in demandes(en_base) if d.type is TypeDemande.sortie_classement)
    assert sortie.etat is EtatDemande.validee


def test_valide_par_un_collaborateur_la_place_reste_au_classement(
    client: TestClient,
    ama: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    semestre: Semestre,  # noqa: F811
) -> None:
    point(en_base, ama.id, 100, "ama", semestre_id=semestre.id)
    retenir(en_base, ama.id)
    connecter(client, "ama").post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    lecteur = equipe(client, creer_collaborateur, "suppressions", droits=SUPPRESSIONS)
    (demande,) = file(lecteur)

    # La case ne vaut que pour un super-administrateur.
    assert decider(lecteur, demande, sortir_du_classement=True).status_code == 200

    assert "Ama du Golfe" in [ligne.nom for ligne in classement(en_base).lignes]
    sortie = next(d for d in demandes(en_base) if d.type is TypeDemande.sortie_classement)
    assert (sortie.etat, sortie.cause) == (EtatDemande.en_cours, "suppression_compte")


def test_une_suppression_validee_previent_par_e_mail(
    client: TestClient,
    ama: Utilisateur,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.courriel import envoi as courriel

    partis: list[tuple[str, str]] = []

    async def envoyer(destinataire: str, sujet: str, texte: str, html: str | None = None) -> None:
        partis.append((destinataire, texte))

    monkeypatch.setattr(courriel, "envoyer", envoyer)
    en_base(lambda db: db.execute(update(Utilisateur).where(Utilisateur.id == ama.id).values(email="ama@example.org")))
    connecter(client, "ama").post(EFFACEMENT, json={"mot_de_passe": MOT_DE_PASSE})
    lecteur = equipe(client, creer_collaborateur, "suppressions", droits=SUPPRESSIONS)
    (demande,) = file(lecteur)

    assert decider(lecteur, demande).status_code == 200

    # Le compte en effacement ne lit plus ses notifications : l'avis et la date partent par e-mail.
    prevu = compte(en_base, ama.id).effacement_prevu_le
    assert prevu is not None
    ((adresse, texte),) = partis
    assert adresse == "ama@example.org"
    assert f"{prevu:%d/%m/%Y}" in texte
    assert "Garder mon compte" in texte
