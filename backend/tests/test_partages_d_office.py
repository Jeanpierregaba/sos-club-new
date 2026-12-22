"""Partages validés d'office (spec 078, ADR-0023) : points à la déclaration, une seule fois, et retrait par l'équipe
qui les annule, part du club comprise.

Écrits avant le code : la fonctionnalité crédite et annule des points (docs/TESTING.md)."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.admin.models import JournalAudit
from app.comptes.models import Utilisateur
from app.moderation.models import DecisionModeration, EtatContenu, TypeDecision
from app.points.models import LigneBareme, MouvementPoints
from app.validations.models import CauseDemande, DemandeValidation, EtatDemande, TypeDemande
from tests.commentaires import FILE, MODERATION, connecter, contenu, decider, lignes, notifications, publier_article
from tests.partages import DECIDER_PARTAGES, PARTAGES_MOI, declare, declarer, moderateur_partages

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres]


@pytest.fixture
def scene(client: TestClient, creer_eleve: Callable[..., Utilisateur], creer_collaborateur: Callable[..., Any]) -> Any:
    redactrice = creer_eleve()
    lecteur = creer_eleve("eleve2", affiche="Kofi des Plateaux")
    nav_redactrice = connecter(client, "eleve1")
    # Spec 079 : retiré par un super-administrateur, le partage perd ses points aussitôt.
    admin = moderateur_partages(client, creer_collaborateur, super_admin=True)
    return {
        "adresse": publier_article(nav_redactrice, admin),
        "redactrice": redactrice,
        "lecteur": lecteur,
        "nav_redactrice": nav_redactrice,
        "nav_lecteur": connecter(client, "eleve2"),
        "admin": admin,
    }


def _mouvements(en_base: Callable[..., Any], utilisateur: Utilisateur) -> list[MouvementPoints]:
    return [m for m in lignes(en_base, utilisateur.id) if m.action.endswith((".partage", ".republication"))]


def _total(en_base: Callable[..., Any], utilisateur: Utilisateur) -> int:
    return sum(m.montant for m in _mouvements(en_base, utilisateur))


def _mien(navigateur: Any, rang: int = 0) -> dict[str, Any]:
    return dict(navigateur.get(PARTAGES_MOI).json()["partages"][rang])


# Déclaration ---------------------------------------------------------------------------------------------------


def test_une_republication_est_validee_et_rapporte_dix_points(scene: Any, en_base: Callable[..., Any]) -> None:
    partage = declare(scene["nav_lecteur"], scene["adresse"], "facebook")

    assert (partage["etat"], partage["points"]) == ("approuve", 10)
    (gain,) = _mouvements(en_base, scene["lecteur"])
    assert (gain.action, gain.montant, gain.valide_par) == ("eleve.republication", 10, None)
    en_ligne = contenu(en_base, partage["id"])
    assert (en_ligne.etat, en_ligne.adresse) == (EtatContenu.publie, None)
    decision = en_base(
        lambda db: db.scalar(select(DecisionModeration).where(DecisionModeration.contenu_id == en_ligne.id))
    )
    assert (decision.decision, decision.decide_par) == (TypeDecision.approuver, None)
    # La page le lui dit aussitôt : pas de notification en plus.
    assert notifications(en_base, scene["lecteur"].id) == []
    journal = en_base(lambda db: db.scalars(select(JournalAudit.action).where(JournalAudit.cible_id == partage["id"])))
    assert set(journal) == {"partage_soumis", "partage_publie_d_office"}


def test_lautrice_gagne_cinquante_points_par_reseau(scene: Any, en_base: Callable[..., Any]) -> None:
    for reseau in ("facebook", "instagram"):
        declare(scene["nav_redactrice"], scene["adresse"], reseau)

    assert [m.montant for m in _mouvements(en_base, scene["redactrice"])] == [50, 50]


def test_la_part_du_club_est_creditee(scene: Any, creer_club: Callable[..., Any], en_base: Callable[..., Any]) -> None:
    club = creer_club(scene["lecteur"], nom="Club Santé du Lycée")

    declare(scene["nav_lecteur"], scene["adresse"], "facebook")

    (gain,) = _mouvements(en_base, scene["lecteur"])
    assert (gain.club_id, gain.demi_points_club) == (club.id, 10)


def test_deux_declarations_simultanees_ne_creditent_quune_fois(scene: Any, en_base: Callable[..., Any]) -> None:
    with ThreadPoolExecutor(2) as fils:
        reponses = list(
            fils.map(lambda _: declarer(scene["nav_lecteur"], scene["adresse"], "facebook").status_code, range(2))
        )

    assert sorted(reponses) == [201, 409]
    assert _total(en_base, scene["lecteur"]) == 10


def test_une_action_desactivee_valide_sans_points_et_son_retrait_nannule_rien(
    scene: Any, en_base: Callable[..., Any]
) -> None:
    en_base(
        lambda db: db.execute(update(LigneBareme).where(LigneBareme.code == "eleve.republication").values(actif=False))
    )
    partage = declare(scene["nav_lecteur"], scene["adresse"], "facebook")
    assert (partage["etat"], partage["points"]) == ("approuve", None)

    assert decider(scene["admin"], partage["id"], "depublier", "Faux lien.").status_code == 200
    assert _mouvements(en_base, scene["lecteur"]) == []


# Retrait -------------------------------------------------------------------------------------------------------


def test_un_retrait_annule_les_points_et_previent_lauteur(
    scene: Any, creer_club: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    creer_club(scene["lecteur"], nom="Club Santé du Lycée")
    partage = declare(scene["nav_lecteur"], scene["adresse"], "facebook")

    reponse = decider(scene["admin"], partage["id"], "depublier", "Le lien ne mène pas à l'article.")

    assert reponse.status_code == 200, reponse.text
    assert (reponse.json()["etat"], reponse.json()["republication_possible"]) == ("depublie", False)
    mouvements = _mouvements(en_base, scene["lecteur"])
    assert sorted(m.montant for m in mouvements) == [-10, 10]
    assert sum(m.demi_points_club or 0 for m in mouvements) == 0
    (avis,) = notifications(en_base, scene["lecteur"].id)
    assert avis.type == "partage_depublie"
    assert "a été retiré, avec les points" in avis.titre
    mien = _mien(scene["nav_lecteur"])
    assert (mien["etat"], mien["motif"], mien["points"]) == ("retire", "Le lien ne mène pas à l'article.", None)


def test_un_second_retrait_est_refuse(scene: Any, en_base: Callable[..., Any]) -> None:
    partage = declare(scene["nav_lecteur"], scene["adresse"], "facebook")
    decider(scene["admin"], partage["id"], "depublier", "Faux lien.")

    assert decider(scene["admin"], partage["id"], "depublier", "Encore.").status_code == 409
    assert _total(en_base, scene["lecteur"]) == 0


def test_un_retrait_nannule_pas_deux_fois_des_points_deja_annules(scene: Any, en_base: Callable[..., Any]) -> None:
    from app.points import service as points

    partage = declare(scene["nav_lecteur"], scene["adresse"], "facebook")
    gain = _mouvements(en_base, scene["lecteur"])[0]

    async def annuler(db: Any) -> None:
        await points.annuler(db, await db.get(MouvementPoints, gain.id), motif="Publication supprimée.")

    en_base(annuler)

    assert decider(scene["admin"], partage["id"], "depublier", "Faux lien.").status_code == 200
    assert _total(en_base, scene["lecteur"]) == 0


def test_apres_un_retrait_un_bon_lien_rapporte_les_points(scene: Any, en_base: Callable[..., Any]) -> None:
    premier = declare(scene["nav_lecteur"], scene["adresse"], "facebook")
    decider(scene["admin"], premier["id"], "depublier", "Faux lien.")

    second = declare(scene["nav_lecteur"], scene["adresse"], "facebook")

    assert (second["etat"], second["points"]) == ("approuve", 10)
    assert _total(en_base, scene["lecteur"]) == 10
    # Et son retrait annule bien ces nouveaux points, pas ceux du premier.
    decider(scene["admin"], second["id"], "depublier", "Encore un faux lien.")
    assert _total(en_base, scene["lecteur"]) == 0
    assert [p["etat"] for p in scene["nav_lecteur"].get(PARTAGES_MOI).json()["partages"]] == ["retire", "retire"]


def test_un_partage_retire_ne_se_republie_pas(scene: Any, en_base: Callable[..., Any]) -> None:
    partage = declare(scene["nav_lecteur"], scene["adresse"], "facebook")
    decider(scene["admin"], partage["id"], "depublier", "Faux lien.")

    assert decider(scene["admin"], partage["id"], "republier").status_code == 409
    assert _total(en_base, scene["lecteur"]) == 0


# Droits --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("droits", [MODERATION, (MODERATION - {("moderation", "depublier")}) | DECIDER_PARTAGES])
def test_il_faut_les_deux_droits_pour_retirer(
    client: TestClient, scene: Any, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any], droits: Any
) -> None:
    partage = declare(scene["nav_lecteur"], scene["adresse"], "facebook")
    simple = moderateur_partages(client, creer_collaborateur, "simple", droits=droits)

    assert decider(simple, partage["id"], "depublier", "Faux lien.").status_code == 403
    assert _total(en_base, scene["lecteur"]) == 10


def test_un_moderateur_dune_autre_dre_ne_voit_pas_le_partage(
    client: TestClient, scene: Any, creer_collaborateur: Callable[..., Any]
) -> None:
    partage = declare(scene["nav_lecteur"], scene["adresse"], "facebook")
    regional = moderateur_partages(client, creer_collaborateur, "regional", perimetre_dre="kara")

    assert regional.get(f"{FILE}/{partage['id']}").status_code == 404
    reponse = regional.post(f"{FILE}/{partage['id']}/depublier", json={"version": 1, "motif": "Non."})
    assert reponse.status_code == 404


# Spec 079 : sans super-administrateur, la baisse attend sa validation -----------------------------------------


def test_retire_par_un_moderateur_la_baisse_attend_sa_validation(
    client: TestClient, scene: Any, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    moderateur = moderateur_partages(client, creer_collaborateur, "moderateur2")
    partage = declare(scene["nav_lecteur"], scene["adresse"], "facebook")
    (gain,) = _mouvements(en_base, scene["lecteur"])

    assert decider(moderateur, partage["id"], "depublier", "Faux lien.").status_code == 200

    # Le partage est retiré, mais ses points restent jusqu'à la décision d'un super-administrateur.
    assert contenu(en_base, partage["id"]).etat is EtatContenu.depublie
    assert _total(en_base, scene["lecteur"]) == 10
    (demande,) = en_base(lambda db: db.scalars(select(DemandeValidation))).all()
    assert (demande.type, demande.etat, demande.cause, demande.mouvement_id, demande.utilisateur_id) == (
        TypeDemande.baisse_points,
        EtatDemande.en_cours,
        CauseDemande.partage_retire,
        gain.id,
        scene["lecteur"].id,
    )

    # Un bon lien déclaré ensuite rapporte ses points, sous une nouvelle clé.
    second = declare(scene["nav_lecteur"], scene["adresse"], "facebook")
    assert (second["etat"], second["points"]) == ("approuve", 10)
    assert _total(en_base, scene["lecteur"]) == 20

    # Retiré à son tour, le second partage ne vise que son propre gain : celui du premier attend déjà.
    assert decider(moderateur, second["id"], "depublier", "Faux lien aussi.").status_code == 200
    demandes = en_base(lambda db: db.scalars(select(DemandeValidation))).all()
    assert len(demandes) == 2
    assert len({d.mouvement_id for d in demandes}) == 2
    assert _total(en_base, scene["lecteur"]) == 20
