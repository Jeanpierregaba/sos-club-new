"""Publication d'office et retrait des commentaires (spec 025, puis 062 et ADR-0018) : points (+5 une fois, 5 rémunérés
par jour), club bénéficiaire, notifications, retrait par l'équipe (droit, périmètre, motif) et décision des
commentaires restés en file depuis avant la spec 062.

La publication crédite des points et décide de ce qui devient public (docs/TESTING.md)."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.admin.models import JournalAudit
from app.comptes.models import Utilisateur
from app.moderation.models import Contenu, DecisionModeration, EtatContenu, TypeDecision
from tests.commentaires import (
    FILE,
    MIENS,
    connecter,
    contenu,
    decider,
    envoyer,
    lignes,
    moderateur,
    notifications,
    publics,
    publier_article,
    sans_publication_d_office,
)
from tests.conftest import Navigateur, connecter_admin

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres]

ADMIN = "/api/admin/commentaires"


@pytest.fixture
def scene(client: TestClient, creer_eleve: Callable[..., Utilisateur], creer_collaborateur: Callable[..., Any]) -> Any:
    redactrice = creer_eleve()
    lecteur = creer_eleve("eleve2", affiche="Kofi des Plateaux")
    navigateur_redactrice = connecter(client, "eleve1")
    admin = moderateur(client, creer_collaborateur)
    adresse = publier_article(navigateur_redactrice, admin)
    return {
        "adresse": adresse,
        "redactrice": redactrice,
        "navigateur_redactrice": navigateur_redactrice,
        "lecteur": lecteur,
        "navigateur": connecter(client, "eleve2"),
        "admin": admin,
    }


def retirer(navigateur: Any, contenu_id: str, motif: str = "Propos blessant envers un élève.") -> Any:
    return navigateur.post(f"{ADMIN}/{contenu_id}/retirer", json={"motif": motif})


def gains(en_base: Callable[..., Any], utilisateur_id: UUID) -> list[Any]:
    return [g for g in lignes(en_base, utilisateur_id) if g.action.endswith("commentaire")]


# Publication d'office ----------------------------------------------------------------------------------------------


def test_la_publication_d_office_credite_cinq_points_une_fois_sans_modérateur(
    scene: Any, en_base: Callable[..., Any]
) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])

    publie = contenu(en_base, commentaire["id"])
    assert publie.etat is EtatContenu.publie
    assert publie.adresse is None
    assert publie.publie_le is not None
    assert [(g.action, g.montant, g.cle, g.valide_par) for g in gains(en_base, scene["lecteur"].id)] == [
        ("eleve.commentaire", 5, f"commentaire:{commentaire['id']}", None)
    ]
    decision = en_base(
        lambda db: db.scalar(select(DecisionModeration).where(DecisionModeration.contenu_id == publie.id))
    )
    assert (decision.decision, decision.decide_par) == (TypeDecision.approuver, None)


def test_un_encadreur_recoit_les_points_du_bareme_encadreur(
    client: TestClient, scene: Any, creer_encadreur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    encadreur = creer_encadreur()
    envoyer(connecter(client, "encadreur1"), scene["adresse"])

    assert [g.action for g in gains(en_base, encadreur.id)] == ["encadreur.commentaire"]


def test_au_dela_de_cinq_commentaires_du_jour_le_suivant_est_publie_sans_points(
    scene: Any, en_base: Callable[..., Any]
) -> None:
    for numero in range(6):
        commentaire = envoyer(scene["navigateur"], scene["adresse"], f"Commentaire {numero}")

    assert len([g for g in gains(en_base, scene["lecteur"].id) if g.action == "eleve.commentaire"]) == 5
    assert contenu(en_base, commentaire["id"]).etat is EtatContenu.publie


def test_les_commentaires_retires_par_lequipe_gardent_leurs_points_et_comptent_au_plafond(
    scene: Any, en_base: Callable[..., Any]
) -> None:
    for numero in range(5):
        commentaire = envoyer(scene["navigateur"], scene["adresse"], f"Commentaire {numero}")
        assert retirer(scene["admin"], commentaire["id"]).status_code == 204
    envoyer(scene["navigateur"], scene["adresse"], "Le sixième")

    assert len(gains(en_base, scene["lecteur"].id)) == 5


def test_le_club_de_leleve_affilie_est_enregistre(
    scene: Any, creer_club: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    club = creer_club(scene["lecteur"], nom="Club Santé du Lycée")
    commentaire = envoyer(scene["navigateur"], scene["adresse"])

    assert contenu(en_base, commentaire["id"]).club_beneficiaire_id == club.id


def test_un_eleve_sans_club_recoit_ses_points_sans_club_beneficiaire(scene: Any, en_base: Callable[..., Any]) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])

    assert contenu(en_base, commentaire["id"]).club_beneficiaire_id is None
    assert any(g.action == "eleve.commentaire" for g in lignes(en_base, scene["lecteur"].id))


def test_la_redactrice_est_prevenue_pas_le_commentateur(scene: Any, en_base: Callable[..., Any]) -> None:
    avant = len(notifications(en_base, scene["redactrice"].id))

    envoyer(scene["navigateur"], scene["adresse"])

    assert notifications(en_base, scene["lecteur"].id) == []
    nouvelles = notifications(en_base, scene["redactrice"].id)[avant:]
    assert [a.type for a in nouvelles] == ["article_commentaire"]
    assert "Le lavage des mains au lycée" in nouvelles[0].titre
    assert nouvelles[0].lien == f"/articles/{scene['adresse']}"


def test_lauteure_de_larticle_nest_pas_prevenue_de_son_propre_commentaire(
    scene: Any, en_base: Callable[..., Any]
) -> None:
    avant = len(notifications(en_base, scene["redactrice"].id))

    envoyer(scene["navigateur_redactrice"], scene["adresse"], "Merci pour vos retours !")

    assert notifications(en_base, scene["redactrice"].id)[avant:] == []


def test_la_publication_est_journalisee_au_nom_de_lauteur(scene: Any, en_base: Callable[..., Any]) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])

    actions = en_base(
        lambda db: db.execute(
            select(JournalAudit.action, JournalAudit.auteur_id).where(JournalAudit.cible_id == commentaire["id"])
        )
    ).all()
    assert sorted(actions) == [
        ("commentaire_publie_d_office", scene["lecteur"].id),
        ("commentaire_soumis", scene["lecteur"].id),
    ]


def test_un_collaborateur_ne_commente_pas(scene: Any, en_base: Callable[..., Any]) -> None:
    """Un collaborateur n'a pas de profil d'élève ni d'encadrant : il ne peut donc pas commenter."""
    reponse = scene["admin"].post(f"/api/articles/{scene['adresse']}/commentaires", json={"texte": "Bravo"})

    assert reponse.status_code == 403
    assert en_base(lambda db: db.scalar(select(Contenu.id).where(Contenu.type == "commentaire"))) is None


def test_vingt_brouillons_darticles_ne_bloquent_pas_un_commentaire(scene: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.moderation import service
    from tests.commentaires import ARTICLES, commenter

    monkeypatch.setattr(service, "MAX_BROUILLONS", 1)
    scene["navigateur"].post(
        ARTICLES,
        json={"titre": "Mon brouillon", "chapo": "Un chapo assez long.", "texte": "Texte.",
              "axe_code": "sante-environnement", "afficher_club": True},
    )  # fmt: skip

    assert commenter(scene["navigateur"], scene["adresse"]).status_code == 201


# Retrait par l'équipe ----------------------------------------------------------------------------------------------


def test_lequipe_retire_un_commentaire_qui_reste_en_base(
    client: TestClient, scene: Any, en_base: Callable[..., Any]
) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])

    reponse = retirer(scene["admin"], commentaire["id"])

    assert reponse.status_code == 204, reponse.text
    assert publics(client, scene["adresse"]).json()["total"] == 0
    retire = contenu(en_base, commentaire["id"])
    assert retire.etat is EtatContenu.depublie
    avis = notifications(en_base, scene["lecteur"].id)
    assert [(a.type, a.message, a.lien) for a in avis] == [
        ("commentaire_depublie", "Propos blessant envers un élève.", "/mes-commentaires")
    ]
    miens = scene["navigateur"].get(MIENS).json()["commentaires"]
    assert (miens[0]["etat"], miens[0]["motif"]) == ("depublie", "Propos blessant envers un élève.")
    journal = en_base(
        lambda db: db.scalar(
            select(JournalAudit).where(
                JournalAudit.cible_id == commentaire["id"], JournalAudit.action == "commentaire_depublie"
            )
        )
    )
    assert journal is not None
    assert "texte" not in (journal.details or {})


def test_un_retrait_deja_fait_repond_409(scene: Any) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])
    retirer(scene["admin"], commentaire["id"])

    assert retirer(scene["admin"], commentaire["id"]).status_code == 409


def test_un_commentaire_retire_par_son_auteur_repond_409(scene: Any) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])
    scene["navigateur"].delete(f"{MIENS}/{commentaire['id']}")

    assert retirer(scene["admin"], commentaire["id"]).status_code == 409


@pytest.mark.parametrize("motif", ["", "Court.", "         court    "])
def test_le_retrait_exige_un_motif_de_dix_caracteres(scene: Any, motif: str, en_base: Callable[..., Any]) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])

    assert retirer(scene["admin"], commentaire["id"], motif).status_code == 422
    assert contenu(en_base, commentaire["id"]).etat is EtatContenu.publie


def test_un_identifiant_qui_nest_pas_un_commentaire_repond_404(scene: Any, en_base: Callable[..., Any]) -> None:
    article_id = en_base(lambda db: db.scalar(select(Contenu.id).where(Contenu.adresse == scene["adresse"])))

    assert retirer(scene["admin"], str(article_id)).status_code == 404
    assert retirer(scene["admin"], str(uuid4())).status_code == 404


def test_sans_le_droit_de_depublier_le_retrait_est_refuse(
    client: TestClient, scene: Any, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])
    creer_collaborateur(
        "lecteur_moderation",
        droits={("tableau_de_bord", "consulter"), ("moderation", "consulter"), ("moderation", "approuver")},
        double_auth=True,
    )
    sans_droit = Navigateur(client)
    connecter_admin(sans_droit, "lecteur_moderation")  # type: ignore[arg-type]

    assert retirer(sans_droit, commentaire["id"]).status_code == 403
    assert contenu(en_base, commentaire["id"]).etat is EtatContenu.publie


@pytest.mark.parametrize("role", ["visiteur", "eleve"])
def test_un_visiteur_ou_un_eleve_ne_retire_pas(client: TestClient, scene: Any, role: str) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])
    if role == "visiteur":
        client.cookies.clear()
        navigateur: Any = client
    else:
        navigateur = scene["navigateur_redactrice"]

    assert retirer(navigateur, commentaire["id"]).status_code in {401, 403}
    assert publics(client, scene["adresse"]).json()["total"] == 1


def test_un_moderateur_dune_autre_dre_ne_voit_pas_le_commentaire(
    client: TestClient, scene: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])
    regional = moderateur(client, creer_collaborateur, "regional", perimetre_dre="kara")

    assert retirer(regional, commentaire["id"]).status_code == 404


def test_un_moderateur_de_la_meme_dre_retire(
    client: TestClient, scene: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    commentaire = envoyer(scene["navigateur"], scene["adresse"])
    regional = moderateur(client, creer_collaborateur, "regional", perimetre_dre="grand-lome")

    assert retirer(regional, commentaire["id"]).status_code == 204


# Commentaires restés en file depuis avant la spec 062 ---------------------------------------------------------------


@pytest.fixture
def ancien(scene: Any, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    with monkeypatch.context() as avant:
        sans_publication_d_office(avant)
        return envoyer(scene["navigateur"], scene["adresse"], "Envoyé avant la spec 062")


def test_un_ancien_commentaire_en_file_se_decide_comme_avant(
    client: TestClient, scene: Any, ancien: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    # Un commentaire se lit dans l'onglet des contenus automatiques, même s'il attend encore (spec 078).
    file = scene["admin"].get(FILE, params={"automatiques": True}).json()["contenus"]
    element = next(c for c in file if c["id"] == ancien["id"])
    assert element["parent"] == {"adresse": scene["adresse"], "titre": "Le lavage des mains au lycée"}
    assert decider(scene["admin"], ancien["id"], "corriger", "Reformule ton message.").status_code == 409

    assert decider(scene["admin"], ancien["id"], "approuver").status_code == 200

    assert publics(client, scene["adresse"]).json()["total"] == 1
    assert [g.valide_par for g in gains(en_base, scene["lecteur"].id)] == [
        en_base(lambda db: db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == "moderateur")))
    ]
    assert [a.type for a in notifications(en_base, scene["lecteur"].id)] == ["commentaire_approuve"]


def test_un_ancien_commentaire_refuse_previent_son_auteur(
    scene: Any, ancien: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    assert decider(scene["admin"], ancien["id"], "refuser").status_code == 422
    assert decider(scene["admin"], ancien["id"], "refuser", "Propos blessant.").status_code == 200

    assert [(a.type, a.message) for a in notifications(en_base, scene["lecteur"].id)] == [
        ("commentaire_refuse", "Propos blessant.")
    ]
    assert gains(en_base, scene["lecteur"].id) == []


def test_un_ancien_commentaire_compte_au_jour_de_son_envoi(
    scene: Any, ancien: dict[str, Any], en_base: Callable[..., Any]
) -> None:
    en_base(
        lambda db: db.execute(
            update(Contenu)
            .where(Contenu.id == UUID(ancien["id"]))
            .values(cree_le=datetime.now(UTC) - timedelta(days=1))
        )
    )
    for numero in range(5):
        envoyer(scene["navigateur"], scene["adresse"], f"Aujourd'hui {numero}")

    # Approuvé aujourd'hui, mais envoyé hier : il compte pour hier, où rien n'a encore été rémunéré.
    decider(scene["admin"], ancien["id"], "approuver")

    assert len(gains(en_base, scene["lecteur"].id)) == 6
