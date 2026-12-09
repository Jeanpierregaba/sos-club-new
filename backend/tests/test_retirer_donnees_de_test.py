"""Retrait des données de test de la production (spec 070) : les comptes de `app.seed_preprod` et leurs figurants,
copiés depuis la préproduction, faussent la carte et les classements.

Écrits avant le code. Partie critique : points et données personnelles (docs/TESTING.md). Les points sont annulés
par des lignes négatives (le registre ne se réécrit jamais), les comptes effacés comme par l'équipe (spec 063), le
compte de l'équipe de test révoqué ; un compte réel du même club n'est jamais touché."""

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid7

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import retirer_donnees_de_test as retrait
from app.admin.models import DoubleAuth
from app.clubs.models import Adhesion, Club, ClubAxe, EtatAdhesion, EtatClub, Poste, PosteBureau
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.config import settings
from app.eleves.models import Classe
from app.points import service as points
from app.points.models import MouvementPoints
from app.seed_commun import (
    mot_de_passe_aleatoire,
    preparer_collaborateur,
    preparer_compte,
    preparer_eleve,
)
from app.seed_preprod import NOM_CLUB, semer

pytestmark = pytest.mark.usefixtures("annuaire")

IDENTIFIANTS_DE_TEST = {"preprod.admin", "preprod.encadreur", "preprod.eleve", "preprod.president"}


@pytest.fixture
def club_de_test(en_base: Callable[..., Any], monkeypatch: pytest.MonkeyPatch) -> UUID:
    """La production après la copie : le seed de préproduction, puis l'environnement « prod ». Un vrai
    super-administrateur existe, comme en production."""
    monkeypatch.setattr(settings, "environnement", "preprod")
    en_base(semer)
    monkeypatch.setattr(settings, "environnement", "prod")

    async def preparer(db: AsyncSession) -> UUID:
        admin = await preparer_compte(
            db, "vrai.admin", "Afi", "Réel", Role.admin, mot_de_passe_aleatoire(), "vrai.admin@exemple.tg"
        )
        await preparer_collaborateur(db, admin, None, None)
        club = await db.scalar(select(Club).where(Club.nom == NOM_CLUB))
        assert club is not None
        return club.id

    return en_base(preparer)


def compte(en_base: Callable[..., Any], identifiant: str) -> Utilisateur | None:
    return en_base(lambda db: db.scalar(select(Utilisateur).where(Utilisateur.identifiant == identifiant)))


def ids_de_test(en_base: Callable[..., Any]) -> list[UUID]:
    async def lire(db: AsyncSession) -> list[UUID]:
        return list(
            (
                await db.scalars(
                    select(Utilisateur.id).where(
                        Utilisateur.identifiant.in_(IDENTIFIANTS_DE_TEST)
                        | Utilisateur.identifiant.like("figurant.preprod.%")
                    )
                )
            ).all()
        )

    return en_base(lire)


def crediter(en_base: Callable[..., Any], utilisateur_id: UUID, club_id: UUID, montant: int) -> None:
    """Un gain avec la part du club, écrit directement : le barème actuel n'entre pas en jeu."""
    en_base(
        lambda db: db.execute(
            MouvementPoints.__table__.insert().values(
                id=uuid7(), utilisateur_id=utilisateur_id, action="eleve.republication", montant=montant,
                cle=f"test:{uuid7()}", club_id=club_id, demi_points_club=montant,
            )
        )
    )  # fmt: skip


def crediter_club(en_base: Callable[..., Any], club_id: UUID, montant: int) -> None:
    """Une ligne du compte collectif du club (spec 038)."""
    en_base(
        lambda db: db.execute(
            MouvementPoints.__table__.insert().values(
                id=uuid7(), utilisateur_id=None, action="club.quiz_eleve", montant=montant, cle=f"test:{uuid7()}",
                club_id=club_id, demi_points_club=2 * montant,
            )
        )
    )  # fmt: skip


def score(en_base: Callable[..., Any], club_id: UUID) -> float:
    return en_base(lambda db: points.scores_des_clubs(db, [club_id])).get(club_id, 0)


def total(en_base: Callable[..., Any], utilisateur_id: UUID) -> int:
    return en_base(
        lambda db: db.scalar(
            select(func.coalesce(func.sum(MouvementPoints.montant), 0)).where(
                MouvementPoints.utilisateur_id == utilisateur_id
            )
        )
    )


def nombre_de_lignes(en_base: Callable[..., Any]) -> int:
    return en_base(lambda db: db.scalar(select(func.count()).select_from(MouvementPoints)))


def eleve_reel(en_base: Callable[..., Any], club_id: UUID) -> UUID:
    """Un vrai élève du même établissement, affilié au club, secrétaire du bureau."""

    async def preparer(db: AsyncSession) -> UUID:
        club = await db.get(Club, club_id)
        assert club is not None
        eleve = await preparer_compte(db, "eleve.reel", "Yawa", "Réelle", Role.eleve, mot_de_passe_aleatoire())
        await preparer_eleve(db, eleve, "YawaReelle", Classe.premiere, club.etablissement_id, confirmer=True)
        adhesion = await db.scalar(select(Adhesion).where(Adhesion.eleve_id == eleve.id))
        assert adhesion is not None
        db.add(PosteBureau(club_id=club_id, adhesion_id=adhesion.id, poste=Poste.secretaire_general))
        return eleve.id

    return en_base(preparer)


def appliquer(en_base: Callable[..., Any]) -> retrait.Bilan:
    return en_base(retrait.retirer)


# Environnement ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("environnement", "forcer", "autorise"), [
    ("prod", False, True),
    ("preprod", False, False),
    ("develop", False, False),
    ("preprod", True, True),
    ("develop", True, True),
])  # fmt: skip
def test_ne_tourne_qu_en_production_sauf_forcer(environnement: str, forcer: bool, autorise: bool) -> None:
    assert retrait.autorise(environnement, forcer=forcer) is autorise


def test_la_commande_refuse_en_preproduction(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "environnement", "preprod")

    assert retrait.main(["--appliquer"]) == 1


# Étape à blanc ----------------------------------------------------------------------------------------------------


def test_l_etape_a_blanc_liste_sans_rien_ecrire(club_de_test: UUID, en_base: Callable[..., Any]) -> None:
    crediter(en_base, compte(en_base, "preprod.president").id, club_de_test, 40)  # type: ignore[union-attr]
    lignes = nombre_de_lignes(en_base)

    bilan = en_base(retrait.trouver)

    identifiants = {c.identifiant for c in bilan.comptes}
    assert IDENTIFIANTS_DE_TEST <= identifiants
    # 4 comptes du seed, 2 encadrants et 20 élèves figurants.
    assert len(bilan.comptes) == 26
    assert all(i in IDENTIFIANTS_DE_TEST or i.startswith("figurant.preprod.") for i in identifiants)
    assert [c.id for c in bilan.clubs] == [club_de_test]
    assert bilan.lignes_de_points >= 1
    # Le club de test se videra : l'étape à blanc l'annonce.
    assert bilan.clubs_vides == [club_de_test]
    # Rien n'a changé.
    assert nombre_de_lignes(en_base) == lignes
    assert compte(en_base, "preprod.eleve") is not None
    assert en_base(lambda db: db.get(Club, club_de_test)).etat is EtatClub.actif


def test_un_identifiant_proche_n_est_pas_vise(club_de_test: UUID, en_base: Callable[..., Any]) -> None:
    """Seuls les identifiants exacts du seed sont visés : un compte réel qui leur ressemble reste."""

    async def preparer(db: AsyncSession) -> None:
        for identifiant in ("preprod.eleve2", "mon.preprod.eleve", "figurant.preprod.ami"):
            await preparer_compte(db, identifiant, "Réel", "Compte", Role.eleve, mot_de_passe_aleatoire())

    en_base(preparer)

    identifiants = {c.identifiant for c in en_base(retrait.trouver).comptes}
    assert identifiants.isdisjoint({"preprod.eleve2", "mon.preprod.eleve", "figurant.preprod.ami"})


# Retrait -------------------------------------------------------------------------------------------------------------


def test_les_points_de_test_sont_annules_sans_reecrire_le_registre(
    club_de_test: UUID, en_base: Callable[..., Any]
) -> None:
    president = compte(en_base, "preprod.president")
    assert president is not None
    crediter(en_base, president.id, club_de_test, 40)
    crediter_club(en_base, club_de_test, 25)
    assert score(en_base, club_de_test) > 0
    lignes = nombre_de_lignes(en_base)

    bilan = appliquer(en_base)

    assert total(en_base, president.id) == 0
    assert score(en_base, club_de_test) == 0
    # Chaque gain garde sa ligne et reçoit une annulation motivée.
    assert nombre_de_lignes(en_base) == lignes + bilan.annulations
    annulations = en_base(
        lambda db: db.scalars(select(MouvementPoints).where(MouvementPoints.annule_id.is_not(None)))
    ).all()
    assert annulations
    assert all(a.motif == retrait.MOTIF for a in annulations)


def test_les_comptes_de_test_sont_effaces_et_l_admin_revoque(club_de_test: UUID, en_base: Callable[..., Any]) -> None:
    ids = ids_de_test(en_base)
    admin = compte(en_base, "preprod.admin")
    assert admin is not None

    appliquer(en_base)

    for utilisateur_id in ids:
        utilisateur = en_base(lambda db, i=utilisateur_id: db.get(Utilisateur, i, populate_existing=True))
        if utilisateur.id == admin.id:
            assert utilisateur.statut is StatutCompte.revoque
            assert en_base(lambda db: db.get(DoubleAuth, admin.id)) is None
        else:
            assert utilisateur.statut is StatutCompte.efface
            assert utilisateur.identifiant.startswith("efface-")
    adhesions = en_base(
        lambda db: db.scalars(
            select(Adhesion).where(Adhesion.club_id == club_de_test, Adhesion.etat == EtatAdhesion.active)
        )
    ).all()
    assert adhesions == []


def test_le_club_vide_redevient_en_constitution_sous_son_nom(club_de_test: UUID, en_base: Callable[..., Any]) -> None:
    appliquer(en_base)

    club = en_base(lambda db: db.get(Club, club_de_test, populate_existing=True))
    assert club.etat is EtatClub.en_constitution
    assert club.nom.startswith("Club Santé — ")
    assert club.nom != NOM_CLUB
    assert club.description is None
    assert club.president_id is None
    assert club.actif_le is None
    assert en_base(lambda db: db.scalars(select(ClubAxe).where(ClubAxe.club_id == club_de_test))).all() == []


def test_un_eleve_reel_du_club_reste_intact(club_de_test: UUID, en_base: Callable[..., Any]) -> None:
    reel = eleve_reel(en_base, club_de_test)
    crediter(en_base, reel, club_de_test, 30)
    crediter(en_base, compte(en_base, "preprod.president").id, club_de_test, 40)  # type: ignore[union-attr]
    total_avant = total(en_base, reel)

    appliquer(en_base)

    utilisateur = en_base(lambda db: db.get(Utilisateur, reel, populate_existing=True))
    assert utilisateur.statut is StatutCompte.actif
    assert utilisateur.identifiant == "eleve.reel"
    assert total(en_base, reel) == total_avant
    adhesion = en_base(lambda db: db.scalar(select(Adhesion).where(Adhesion.eleve_id == reel)))
    assert adhesion.etat is EtatAdhesion.active
    poste = en_base(
        lambda db: db.scalar(
            select(PosteBureau).where(PosteBureau.adhesion_id == adhesion.id, PosteBureau.retire_le.is_(None))
        )
    )
    assert poste is not None
    # Le club garde la part de son vrai membre ; il n'est plus au seuil, mais il n'est pas vide.
    part = en_base(
        lambda db: db.scalar(
            select(func.sum(MouvementPoints.demi_points_club)).where(
                MouvementPoints.utilisateur_id == reel, MouvementPoints.club_id == club_de_test
            )
        )
    )
    assert score(en_base, club_de_test) == part / 2 >= 15
    club = en_base(lambda db: db.get(Club, club_de_test, populate_existing=True))
    assert club.etat is EtatClub.en_regularisation
    assert club.nom != NOM_CLUB


def test_un_vrai_membre_parti_garde_ses_points_quand_le_club_se_vide(
    club_de_test: UUID, en_base: Callable[..., Any]
) -> None:
    """Un vrai élève a gagné des points pour le club de test, puis l'a quitté : le club se vide, ses points collectifs
    sont annulés, mais jamais les gains personnels de cet élève."""
    reel = eleve_reel(en_base, club_de_test)
    crediter(en_base, reel, club_de_test, 30)
    crediter_club(en_base, club_de_test, 10)

    async def quitter(db: AsyncSession) -> None:
        adhesion = await db.scalar(select(Adhesion).where(Adhesion.eleve_id == reel))
        assert adhesion is not None
        adhesion.etat = EtatAdhesion.retiree

    en_base(quitter)
    total_avant = total(en_base, reel)
    bilan_a_blanc = en_base(retrait.trouver)
    assert bilan_a_blanc.clubs_vides == [club_de_test]
    assert bilan_a_blanc.lignes_collectives >= 1

    appliquer(en_base)

    assert total(en_base, reel) == total_avant
    annulees = en_base(
        lambda db: db.scalars(
            select(MouvementPoints).where(MouvementPoints.utilisateur_id == reel, MouvementPoints.montant < 0)
        )
    ).all()
    assert annulees == []
    club = en_base(lambda db: db.get(Club, club_de_test, populate_existing=True))
    assert club.etat is EtatClub.en_constitution


def test_relancee_elle_ne_trouve_plus_rien(club_de_test: UUID, en_base: Callable[..., Any]) -> None:
    appliquer(en_base)
    lignes = nombre_de_lignes(en_base)

    bilan = appliquer(en_base)

    assert bilan.comptes == []
    assert bilan.clubs == []
    assert nombre_de_lignes(en_base) == lignes


def test_refuse_s_il_ne_reste_aucun_vrai_super_admin(club_de_test: UUID, en_base: Callable[..., Any]) -> None:
    """Révoquer `preprod.admin` ne doit jamais laisser la production sans super-administrateur."""
    from app.admin.models import Collaborateur

    async def retirer_le_vrai(db: AsyncSession) -> None:
        vrai = await db.scalar(select(Utilisateur).where(Utilisateur.identifiant == "vrai.admin"))
        assert vrai is not None
        collaborateur = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == vrai.id))
        assert collaborateur is not None
        collaborateur.super_admin = False

    en_base(retirer_le_vrai)

    with pytest.raises(retrait.Impossible):
        appliquer(en_base)
    assert compte(en_base, "preprod.eleve") is not None
