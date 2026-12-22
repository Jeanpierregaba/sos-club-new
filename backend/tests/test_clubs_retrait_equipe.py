"""Retrait d'un élève d'un club par l'équipe (spec 064) : depuis le suivi des clubs, avec un motif, le club recalculé
et l'élève prévenu. Spec 079 : immédiat pour qui peut valider les retraits, une demande à valider sinon."""

from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import select

from app.admin.models import JournalAudit
from app.clubs.models import Adhesion, Club, EtatAdhesion, EtatClub
from app.comptes.models import StatutCompte, Utilisateur
from app.notifications.models import Notification
from app.validations.models import Demandeur, DemandeValidation, TypeDemande
from tests.activation import ajouter_eleves, rattacher
from tests.conftest import VERIFICATION_CLUBS, Navigateur, connecter_admin, etablissement_de
from tests.espace_club import connecter

ADMIN = "/api/admin/clubs"
MON_CLUB = "/api/clubs/mon-club-sante"
MOTIF = "Élève parti dans un autre lycée en novembre."
# Le retrait immédiat demande aussi le droit de valider les retraits (spec 079).
RETRAIT_IMMEDIAT = VERIFICATION_CLUBS | {("retraits", "approuver")}

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def etab(en_base: Callable[..., Any]) -> UUID:
    return etablissement_de(en_base, "grand-lome")


@pytest.fixture
def equipe(en_base: Callable[..., Any], creer_encadreur: Callable[..., Any], etab: UUID) -> list[Any]:
    encadreurs = [creer_encadreur(f"encadreur{i}", etablissement_id=etab) for i in range(1, 4)]
    for encadreur in encadreurs:
        rattacher(en_base, encadreur.id, etab)
    return encadreurs


def admin(
    client: Any,
    creer_collaborateur: Callable[..., Any],
    identifiant: str = "verif.clubs",
    droits: set[tuple[str, str]] = RETRAIT_IMMEDIAT,
    **options: Any,
) -> Any:
    creer_collaborateur(identifiant, droits=droits, double_auth=True, **options)
    navigateur = Navigateur(client)
    connecter_admin(navigateur, identifiant)  # type: ignore[arg-type]
    return navigateur


def club(en_base: Callable[..., Any], etab: UUID) -> Club:
    return en_base(
        lambda db: db.scalar(
            select(Club).where(Club.etablissement_id == etab).execution_options(populate_existing=True)
        )
    )


def adhesion_de(en_base: Callable[..., Any], eleve_id: UUID) -> Adhesion:
    return en_base(
        lambda db: db.scalar(
            select(Adhesion).where(Adhesion.eleve_id == eleve_id).execution_options(populate_existing=True)
        )
    )


def url(club_id: UUID, adhesion: Adhesion) -> str:
    return f"{ADMIN}/{club_id}/membres/{adhesion.id}/retirer"


@pytest.fixture
def club_actif(en_base: Callable[..., Any], equipe: list[Any], etab: UUID) -> tuple[Club, list[UUID]]:
    eleves = ajouter_eleves(en_base, etab, 21)
    rattacher(en_base, equipe[0].id, etab)
    lu = club(en_base, etab)
    assert lu.etat is EtatClub.actif
    return lu, eleves


def test_l_equipe_retire_un_eleve_et_le_club_est_recalcule(
    client: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any], club_actif: Any, etab: UUID
) -> None:
    lu, eleves = club_actif
    adhesion = adhesion_de(en_base, eleves[0])
    navigateur = admin(client, creer_collaborateur)

    reponse = navigateur.post(url(lu.id, adhesion), json={"motif": MOTIF, "version": adhesion.version})

    assert reponse.status_code == 200, reponse.text
    assert len(reponse.json()["eleves"]) == 20
    retiree = adhesion_de(en_base, eleves[0])
    assert retiree.etat is EtatAdhesion.retiree
    assert retiree.motif_retrait == MOTIF
    assert retiree.retire_le is not None and retiree.retire_par is not None
    # Sous le seuil : le club reçoit son échéance, comme lors d'un retrait par un encadrant.
    apres = club(en_base, etab)
    assert apres.etat is EtatClub.en_regularisation
    assert apres.regularisation_jusquau is not None

    notes = en_base(lambda db: db.scalars(select(Notification).where(Notification.utilisateur_id == eleves[0])))
    notes = list(notes)
    assert len(notes) == 1
    assert MOTIF in (notes[0].message or "")
    ligne = en_base(
        lambda db: db.scalar(
            select(JournalAudit).where(
                JournalAudit.action == "adhesion_retiree", JournalAudit.cible_id == str(adhesion.id)
            )
        )
    )
    assert ligne.details["par"] == "equipe"
    assert ligne.details["motif"] == MOTIF
    assert ligne.perimetre == "grand-lome"


def test_un_retrait_par_un_encadrant_previent_aussi_l_eleve(
    client: Any, en_base: Callable[..., Any], club_actif: Any, valider_demandes: Callable[..., int]
) -> None:
    _, eleves = club_actif
    adhesion = adhesion_de(en_base, eleves[1])

    reponse = connecter(client, "encadreur1").post(
        f"{MON_CLUB}/affiliations/{adhesion.id}/retirer", json={"motif": "A quitté le lycée.", "version": 1}
    )

    assert reponse.status_code == 200, reponse.text
    # Spec 079 : rien ne change avant la validation, et l'élève n'est pas prévenu d'une simple demande.
    assert adhesion_de(en_base, eleves[1]).etat is EtatAdhesion.active
    assert not list(
        en_base(lambda db: db.scalars(select(Notification).where(Notification.utilisateur_id == eleves[1])))
    )
    assert valider_demandes() == 1
    assert adhesion_de(en_base, eleves[1]).etat is EtatAdhesion.retiree
    notes = list(en_base(lambda db: db.scalars(select(Notification).where(Notification.utilisateur_id == eleves[1]))))
    assert len(notes) == 1 and "A quitté le lycée." in (notes[0].message or "")


def test_un_collaborateur_de_dre_retire_dans_sa_dre_seulement(
    client: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any], club_actif: Any
) -> None:
    lu, eleves = club_actif
    adhesion = adhesion_de(en_base, eleves[0])
    ailleurs = admin(client, creer_collaborateur, "dre.kara", perimetre_dre="kara")
    assert ailleurs.post(url(lu.id, adhesion), json={"motif": MOTIF, "version": 1}).status_code == 404

    chez_lui = admin(client, creer_collaborateur, "dre.lome", perimetre_dre="grand-lome")
    assert chez_lui.post(url(lu.id, adhesion), json={"motif": MOTIF, "version": 1}).status_code == 200


def test_sans_le_droit_d_approuver_le_retrait_est_refuse(
    client: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any], club_actif: Any
) -> None:
    lu, eleves = club_actif
    adhesion = adhesion_de(en_base, eleves[0])
    lecteur = admin(
        client, creer_collaborateur, "lecteur", droits={("tableau_de_bord", "consulter"), ("clubs", "consulter")}
    )

    assert lecteur.post(url(lu.id, adhesion), json={"motif": MOTIF, "version": 1}).status_code == 403
    assert adhesion_de(en_base, eleves[0]).etat is EtatAdhesion.active


def test_un_motif_trop_court_est_refuse(
    client: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any], club_actif: Any
) -> None:
    lu, eleves = club_actif
    adhesion = adhesion_de(en_base, eleves[0])
    navigateur = admin(client, creer_collaborateur)

    assert navigateur.post(url(lu.id, adhesion), json={"motif": "Parti", "version": 1}).status_code == 422
    assert adhesion_de(en_base, eleves[0]).etat is EtatAdhesion.active


def test_le_president_ne_se_retire_pas(
    client: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any], club_actif: Any
) -> None:
    lu, eleves = club_actif

    async def nommer(db: Any) -> None:
        (await db.get(Club, lu.id)).president_id = eleves[0]
        await db.commit()

    en_base(nommer)
    adhesion = adhesion_de(en_base, eleves[0])
    reponse = admin(client, creer_collaborateur).post(url(lu.id, adhesion), json={"motif": MOTIF, "version": 1})

    assert reponse.status_code == 409
    assert "désigne d'abord un autre président" in reponse.json()["detail"]


def test_un_second_retrait_du_meme_eleve_est_refuse(
    client: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any], club_actif: Any
) -> None:
    lu, eleves = club_actif
    adhesion = adhesion_de(en_base, eleves[0])
    navigateur = admin(client, creer_collaborateur)
    corps = {"motif": MOTIF, "version": adhesion.version}

    assert navigateur.post(url(lu.id, adhesion), json=corps).status_code == 200
    assert navigateur.post(url(lu.id, adhesion), json=corps).status_code == 409


def test_une_affiliation_a_confirmer_ou_d_un_autre_club_est_introuvable(
    client: Any,
    en_base: Callable[..., Any],
    creer_collaborateur: Callable[..., Any],
    club_actif: Any,
    etab: UUID,
) -> None:
    lu, _ = club_actif
    attente = ajouter_eleves(en_base, etab, 1, etat=EtatAdhesion.en_attente_validation)
    adhesion = adhesion_de(en_base, attente[0])
    navigateur = admin(client, creer_collaborateur)

    assert navigateur.post(url(lu.id, adhesion), json={"motif": MOTIF, "version": 1}).status_code == 404

    ailleurs = ajouter_eleves(en_base, etablissement_de(en_base, "kara"), 1)
    etrangere = adhesion_de(en_base, ailleurs[0])
    assert navigateur.post(url(lu.id, etrangere), json={"motif": MOTIF, "version": 1}).status_code == 404


def test_un_eleve_suspendu_se_retire_aussi(
    client: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any], club_actif: Any
) -> None:
    lu, eleves = club_actif

    async def suspendre(db: Any) -> None:
        compte = await db.get(Utilisateur, eleves[1])
        compte.statut = StatutCompte.suspendu
        await db.commit()

    en_base(suspendre)
    adhesion = adhesion_de(en_base, eleves[1])
    navigateur = admin(client, creer_collaborateur)

    reponse = navigateur.post(url(lu.id, adhesion), json={"motif": MOTIF, "version": adhesion.version})

    assert reponse.status_code == 200, reponse.text
    assert adhesion_de(en_base, eleves[1]).etat is EtatAdhesion.retiree
    note = en_base(lambda db: db.scalar(select(Notification).where(Notification.utilisateur_id == eleves[1])))
    assert note is not None
    assert "L'équipe des Clubs Santé" in (note.message or "") and MOTIF in (note.message or "")


def test_sans_le_droit_de_valider_les_retraits_l_equipe_ouvre_une_demande(
    client: Any,
    en_base: Callable[..., Any],
    creer_collaborateur: Callable[..., Any],
    club_actif: Any,
    valider_demandes: Callable[..., int],
) -> None:
    lu, eleves = club_actif
    adhesion = adhesion_de(en_base, eleves[0])
    navigateur = admin(client, creer_collaborateur, droits=VERIFICATION_CLUBS)
    corps = {"motif": MOTIF, "version": adhesion.version}

    assert navigateur.post(url(lu.id, adhesion), json=corps).status_code == 200
    # L'élève reste membre, et compte dans son club, jusqu'à la décision ; la même demande ne s'ouvre qu'une fois.
    assert adhesion_de(en_base, eleves[0]).etat is EtatAdhesion.active
    assert club(en_base, lu.etablissement_id).etat is EtatClub.actif
    assert navigateur.post(url(lu.id, adhesion), json=corps).status_code == 200
    demande = en_base(lambda db: db.scalar(select(DemandeValidation)))
    assert (demande.type, demande.par, demande.motif, demande.adhesion_id) == (
        TypeDemande.retrait_affiliation,
        Demandeur.equipe,
        MOTIF,
        adhesion.id,
    )

    assert valider_demandes() == 1
    assert adhesion_de(en_base, eleves[0]).etat is EtatAdhesion.retiree


def test_seul_l_auteur_annule_la_demande_de_retrait_de_l_equipe(
    client: Any, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any], club_actif: Any
) -> None:
    lu, eleves = club_actif
    adhesion = adhesion_de(en_base, eleves[0])
    auteur = admin(client, creer_collaborateur, droits=VERIFICATION_CLUBS)
    auteur.post(url(lu.id, adhesion), json={"motif": MOTIF, "version": adhesion.version})
    annuler = f"{ADMIN}/{lu.id}/membres/{adhesion.id}/retrait"

    # La liste des membres montre la demande, et à qui elle appartient.
    def ligne(navigateur: Any) -> dict[str, Any]:
        membres = navigateur.get(f"{ADMIN}/{lu.id}/membres").json()["membres"]
        (membre,) = [m for m in membres if m["id"] == str(adhesion.id)]
        return membre

    assert (ligne(auteur)["retrait_demande"], ligne(auteur)["retrait_par_moi"]) == (True, True)
    autre = admin(client, creer_collaborateur, "autre.verif", droits=VERIFICATION_CLUBS)
    assert ligne(autre)["retrait_par_moi"] is False
    assert autre.delete(annuler).status_code == 403

    assert auteur.delete(annuler).status_code == 200
    assert ligne(auteur)["retrait_demande"] is False
    assert auteur.delete(annuler).status_code == 409
    assert adhesion_de(en_base, eleves[0]).etat is EtatAdhesion.active
