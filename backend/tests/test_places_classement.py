"""La place gardée au classement (spec 079, ADR-0024) : partie critique, écrite avant d'élargir le code
(docs/TESTING.md). Rien ne fait sortir quelqu'un du classement sans la décision d'un super-administrateur ; un gain y
fait entrer sans validation."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.clubs.models import Adhesion, Club, EtatAdhesion, EtatClub
from app.comptes import effacement
from app.comptes.models import StatutCompte, Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur, EtatVerification
from app.points import classements, places
from app.points import service as points
from app.points.bareme import BIENVENUE_ELEVE
from app.points.models import EtatPlace, PlaceClassement, Semestre, VerificationPlaces
from app.validations.models import CauseDemande, DemandeValidation, EtatDemande, TypeDemande
from tests.conftest import quitter_les_clubs
from tests.test_classements import classement, etablissements_de, point, rattacher, semestre  # noqa: F401

pytestmark = [pytest.mark.usefixtures("annuaire"), pytest.mark.eleves_membres("actif")]


def synchroniser(en_base: Callable[..., Any], *ids: UUID, clubs: tuple[UUID, ...] = ()) -> int:
    return en_base(lambda db: places.synchroniser(db, utilisateurs=list(ids), clubs=list(clubs)))


def retenir(en_base: Callable[..., Any], *ids: UUID) -> None:
    en_base(lambda db: places.retenir(db, utilisateurs=list(ids)))


def place_de(en_base: Callable[..., Any], utilisateur_id: UUID) -> PlaceClassement | None:
    return en_base(
        lambda db: db.scalar(
            select(PlaceClassement)
            .where(PlaceClassement.utilisateur_id == utilisateur_id)
            .execution_options(populate_existing=True)
        )
    )


def sorties(en_base: Callable[..., Any], etat: EtatDemande | None = None) -> list[DemandeValidation]:
    requete = select(DemandeValidation).where(DemandeValidation.type == TypeDemande.sortie_classement)
    if etat is not None:
        requete = requete.where(DemandeValidation.etat == etat)
    return list(en_base(lambda db: db.scalars(requete.execution_options(populate_existing=True))).all())


def noms(en_base: Callable[..., Any], **champs: Any) -> list[str]:
    return [ligne.nom for ligne in classement(en_base, **champs).lignes]


def changer_place(en_base: Callable[..., Any], utilisateur_id: UUID, **valeurs: Any) -> None:
    en_base(
        lambda db: db.execute(
            update(PlaceClassement).where(PlaceClassement.utilisateur_id == utilisateur_id).values(**valeurs)
        )
    )


def suspendre(en_base: Callable[..., Any], utilisateur_id: UUID, statut: StatutCompte) -> None:
    en_base(lambda db: db.execute(update(Utilisateur).where(Utilisateur.id == utilisateur_id).values(statut=statut)))


@pytest.fixture
def ama(creer_eleve: Callable[..., Utilisateur], en_base: Callable[..., Any], semestre: Semestre) -> Utilisateur:  # noqa: F811
    """Une élève membre d'un club actif de Grand Lomé, avec 100 points et sa place."""
    eleve = creer_eleve("ama", "Ama", dre="grand-lome")
    point(en_base, eleve.id, 100, "ama", semestre_id=semestre.id)
    retenir(en_base, eleve.id)
    return eleve


def club_de(en_base: Callable[..., Any], eleve_id: UUID) -> Club:
    return en_base(
        lambda db: db.scalar(
            select(Club)
            .join(Adhesion, Adhesion.club_id == Club.id)
            .where(Adhesion.eleve_id == eleve_id, Adhesion.etat == EtatAdhesion.active)
        )
    )


# Entrer ---------------------------------------------------------------------------------------------------------


def test_un_gain_fait_entrer_au_classement_sans_validation(
    creer_eleve: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
    semestre: Semestre,  # noqa: F811
) -> None:
    eleve = creer_eleve("kofi", "Kofi", dre="grand-lome")

    en_base(lambda db: points.crediter(db, BIENVENUE_ELEVE, eleve.id, f"bienvenue:{eleve.id}"))

    place = place_de(en_base, eleve.id)
    assert place is not None and place.etat is EtatPlace.classee
    assert "Kofi" in noms(en_base, periode=classements.Periode.historique)
    assert sorties(en_base) == []


def test_sans_point_ni_place_rien_nest_a_valider(
    creer_eleve: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    eleve = creer_eleve("kofi", "Kofi", dre="grand-lome")
    en_base(lambda db: quitter_les_clubs(db, eleve.id))

    assert synchroniser(en_base, eleve.id) == 0
    assert place_de(en_base, eleve.id) is None and sorties(en_base) == []


# Une sortie attend la décision, quelle qu'en soit la cause ------------------------------------------------------


def test_une_affiliation_retiree_garde_la_place_avec_le_club_et_ouvre_une_sortie(
    ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    club = club_de(en_base, ama.id)

    en_base(lambda db: quitter_les_clubs(db, ama.id))
    assert synchroniser(en_base, ama.id) == 1

    lignes = classement(en_base).lignes
    assert [(ligne.nom, ligne.club) for ligne in lignes] == [("Ama", club.nom)]
    [demande] = sorties(en_base)
    assert (demande.etat, demande.cause, demande.utilisateur_id) == (
        EtatDemande.en_cours,
        CauseDemande.sans_affiliation,
        ama.id,
    )


@pytest.mark.parametrize(
    ("statut", "cause"),
    [
        (StatutCompte.suspendu, CauseDemande.compte_suspendu),
        (StatutCompte.effacement, CauseDemande.suppression_compte),
    ],
)
def test_un_compte_suspendu_ou_en_suppression_reste_classe(
    ama: Utilisateur, en_base: Callable[..., Any], statut: StatutCompte, cause: CauseDemande
) -> None:
    suspendre(en_base, ama.id, statut)
    synchroniser(en_base, ama.id)

    assert noms(en_base) == ["Ama"]
    assert [d.cause for d in sorties(en_base)] == [cause]


def test_une_fiche_hors_delai_ouvre_une_sortie(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    passe = datetime.now(UTC) - timedelta(days=1)
    en_base(lambda db: db.execute(update(Eleve).where(Eleve.utilisateur_id == ama.id).values(fiche_avant_le=passe)))

    synchroniser(en_base, ama.id)

    assert noms(en_base) == ["Ama"]
    assert [d.cause for d in sorties(en_base)] == [CauseDemande.fiche_incomplete]


def test_un_club_hors_service_garde_ses_membres_et_sa_place(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    club = club_de(en_base, ama.id)
    point(en_base, ama.id, 10, "ama-club", club_id=club.id, demi_points=10)
    en_base(lambda db: places.retenir(db, utilisateurs=[ama.id], clubs=[club.id]))

    en_base(lambda db: db.execute(update(Club).where(Club.id == club.id).values(etat=EtatClub.suspendu)))
    synchroniser(en_base, ama.id, clubs=(club.id,))

    assert noms(en_base) == ["Ama"]
    clubs = classement(en_base, categorie=classements.Categorie.clubs, periode=classements.Periode.historique)
    assert [ligne.nom for ligne in clubs.lignes] == [club.nom]
    assert sorted(d.cause for d in sorties(en_base)) == [CauseDemande.club_hors_service] * 2


def test_un_encadrant_non_verifie_reste_classe(
    creer_encadreur: Callable[..., Utilisateur],
    ama: Utilisateur,
    en_base: Callable[..., Any],
    semestre: Semestre,  # noqa: F811
) -> None:
    prof = creer_encadreur("prof", dre="grand-lome")
    rattacher(en_base, prof.id, club_de(en_base, ama.id).id)
    point(en_base, prof.id, 40, "prof", semestre_id=semestre.id, action="encadreur.bienvenue")
    retenir(en_base, prof.id)

    en_base(
        lambda db: db.execute(
            update(Encadreur).where(Encadreur.utilisateur_id == prof.id).values(etat=EtatVerification.en_attente)
        )
    )
    synchroniser(en_base, prof.id)

    assert len(classement(en_base, categorie=classements.Categorie.encadreurs).lignes) == 1
    assert [d.cause for d in sorties(en_base)] == [CauseDemande.encadrant_non_verifie]


def test_la_dre_et_le_club_restent_ceux_de_la_place_apres_un_depart(
    ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    club = club_de(en_base, ama.id)
    [ailleurs] = etablissements_de(en_base, "kara", 1)

    async def demenager(db: AsyncSession) -> None:
        await quitter_les_clubs(db, ama.id)
        await db.execute(update(Eleve).where(Eleve.utilisateur_id == ama.id).values(etablissement_id=ailleurs))

    en_base(demenager)
    synchroniser(en_base, ama.id)

    [ligne] = classement(en_base).lignes
    assert (ligne.club, ligne.dre) == (club.nom, "Grand Lomé")
    assert noms(en_base, niveau=classements.Niveau.dre, dre="grand-lome") == ["Ama"]
    assert noms(en_base, niveau=classements.Niveau.dre, dre="kara") == []


# Les suites d'une sortie ----------------------------------------------------------------------------------------


def test_relancer_la_synchronisation_nouvre_quune_sortie(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    en_base(lambda db: quitter_les_clubs(db, ama.id))

    assert synchroniser(en_base, ama.id) == 1
    assert synchroniser(en_base, ama.id) == 0
    assert len(sorties(en_base)) == 1


def test_une_autre_cause_corrige_la_sortie_en_cours(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    en_base(lambda db: quitter_les_clubs(db, ama.id))
    synchroniser(en_base, ama.id)

    suspendre(en_base, ama.id, StatutCompte.suspendu)
    synchroniser(en_base, ama.id)

    assert [(d.etat, d.cause) for d in sorties(en_base)] == [(EtatDemande.en_cours, CauseDemande.compte_suspendu)]


def test_le_retour_dans_les_conditions_rend_la_sortie_caduque(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    suspendre(en_base, ama.id, StatutCompte.suspendu)
    synchroniser(en_base, ama.id)

    suspendre(en_base, ama.id, StatutCompte.actif)
    synchroniser(en_base, ama.id)

    [demande] = sorties(en_base)
    assert demande.etat is EtatDemande.caduque and demande.decide_le is not None
    assert place_de(en_base, ama.id).etat is EtatPlace.classee  # type: ignore[union-attr]


def test_une_place_maintenue_ne_rouvre_pas_la_meme_sortie(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    changer_place(en_base, ama.id, etat=EtatPlace.maintenue, causes_maintenues=[CauseDemande.sans_affiliation.value])
    en_base(lambda db: quitter_les_clubs(db, ama.id))

    assert synchroniser(en_base, ama.id) == 0
    assert noms(en_base) == ["Ama"]

    # Une autre cause, elle, est à décider.
    suspendre(en_base, ama.id, StatutCompte.suspendu)
    assert synchroniser(en_base, ama.id) == 1


def test_une_place_liberee_revient_seule_avec_les_conditions(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    changer_place(en_base, ama.id, etat=EtatPlace.liberee)
    suspendre(en_base, ama.id, StatutCompte.suspendu)
    synchroniser(en_base, ama.id)
    assert noms(en_base) == [] and sorties(en_base) == []

    suspendre(en_base, ama.id, StatutCompte.actif)
    synchroniser(en_base, ama.id)

    assert noms(en_base) == ["Ama"]
    assert place_de(en_base, ama.id).etat is EtatPlace.classee  # type: ignore[union-attr]


def test_une_place_exclue_ne_revient_quavec_le_super_administrateur(
    ama: Utilisateur, en_base: Callable[..., Any]
) -> None:
    changer_place(en_base, ama.id, etat=EtatPlace.exclue, motif="Triche avérée au quiz.")

    synchroniser(en_base, ama.id)
    en_base(lambda db: points.crediter(db, BIENVENUE_ELEVE, ama.id, "nouveau-gain"))

    assert noms(en_base, periode=classements.Periode.historique) == []
    assert place_de(en_base, ama.id).etat is EtatPlace.exclue  # type: ignore[union-attr]
    assert sorties(en_base) == []


def test_un_compte_efface_reste_signe_ancien_membre_sans_club(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    en_base(lambda db: effacement.effacer(db, ama.id, par="equipe", auteur=None, motif="Test"))

    [ligne] = classement(en_base).lignes
    assert (ligne.nom, ligne.club) == (classements.ANCIEN_MEMBRE, None)
    assert place_de(en_base, ama.id).club_fige_id is None  # type: ignore[union-attr]
    assert [d.cause for d in sorties(en_base)] == [CauseDemande.compte_efface]


# La vérification régulière --------------------------------------------------------------------------------------


def test_la_verification_complete_trouve_les_ecarts_et_se_date(ama: Utilisateur, en_base: Callable[..., Any]) -> None:
    en_base(lambda db: quitter_les_clubs(db, ama.id))

    async def verifier(db: AsyncSession) -> tuple[int | None, datetime | None]:
        ouvertes = await places.verifier_tout(db)
        return ouvertes, await places.derniere_verification(db)

    ouvertes, faite_le = en_base(verifier)

    assert ouvertes == 1 and faite_le is not None
    assert en_base(lambda db: db.scalar(select(VerificationPlaces.id))) == 1
    # Relancée, elle ne fait rien de plus.
    assert en_base(verifier)[0] == 0
