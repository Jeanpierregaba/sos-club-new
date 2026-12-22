"""Championnat Génie Imhotep : rencontres, qualification, champion et points, primés, clôture (spec 068, ADR-0020).

Écrits avant le code : droits pour la ressource (ADR-0003) et points par le seul journal `mouvement_points`
(ADR-0004), parties critiques de docs/TESTING.md."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.models import JournalAudit
from app.genie_imhotep.models import Edition, EtatInscriptionGenie
from app.points.bareme import CHAMPION_GENIE
from app.points.models import MouvementPoints
from app.validations.models import CauseDemande, DemandeValidation, TypeDemande
from tests.conftest import Navigateur
from tests.genie import (
    ADMIN,
    CLUB,
    TOUT,
    ClubTest,
    aujourdhui,
    collaborateur,
    edition_en_jeu,
    etablissements,
    fiche,
    monter_club,
    reussi,
    valider_en_base,
)

pytestmark = pytest.mark.usefixtures("annuaire")

ETAPES_JUSQUA_FINALE = ("communale", "inspectorale", "regionale", "quart", "demi", "finale")


@pytest.fixture
def chef(client: TestClient, creer_collaborateur: Callable[..., Any]) -> Navigateur:
    return collaborateur(client, creer_collaborateur, "chef.genie", droits=TOUT)


@pytest.fixture
def edition(chef: Navigateur) -> dict[str, Any]:
    return edition_en_jeu(chef)


@pytest.fixture
def fabrique(
    client: TestClient,
    en_base: Callable[..., Any],
    creer_eleve: Callable[..., Any],
    creer_encadreur: Callable[..., Any],
    creer_club: Callable[..., Any],
    edition: dict[str, Any],
) -> Callable[..., ClubTest]:
    """Un club de 6 membres par appel, chacun dans son établissement, inscrit et validé pour l'édition."""
    deja: dict[str, int] = {}

    def fabriquer(
        prefixe: str, dre: str = "grand-lome", etat: EtatInscriptionGenie | None = EtatInscriptionGenie.validee
    ) -> ClubTest:
        rang = deja.get(dre, 0)
        deja[dre] = rang + 1
        lieu = etablissements(en_base, dre, rang + 1)[rang]
        club = monter_club(
            client, en_base, creer_eleve, creer_encadreur, creer_club,
            prefixe=prefixe, dre=dre, nombre_eleves=6, etablissement_id=lieu,
        )  # fmt: skip
        if etat is not None:
            valider_en_base(en_base, club, edition["id"], etat)
        return club

    return fabriquer


def rencontre(
    admin: Navigateur,
    edition: dict[str, Any],
    etape: str,
    a: ClubTest,
    b: ClubTest,
    points: tuple[int, int] = (120, 80),
    **autres: Any,
) -> Any:
    return admin.post(
        f"{ADMIN}/editions/{edition['id']}/rencontres",
        json={
            "etape": etape,
            "groupe": "Golfe, zone 1",
            "club_a_id": str(a.club.id),
            "club_b_id": str(b.club.id),
            "points_a": points[0],
            "points_b": points[1],
            **autres,
        },
    )


def qualifier(admin: Navigateur, edition: dict[str, Any], etape: str, club: ClubTest) -> Any:
    return admin.post(
        f"{ADMIN}/editions/{edition['id']}/qualifications",
        json={"etape": etape, "club_id": str(club.club.id), "motif": "Seul club de son groupe."},
    )


def supprimer(admin: Navigateur, saisie: dict[str, Any]) -> Any:
    return admin.delete(f"{ADMIN}/rencontres/{saisie['id']}", params={"version": saisie["version"]})


def jusqua_la_finale(admin: Navigateur, edition: dict[str, Any], *clubs: ClubTest) -> None:
    """Qualifie des clubs sans rencontre, étape par étape, jusqu'à la finale."""
    for etape in ETAPES_JUSQUA_FINALE:
        for club in clubs:
            reussi(qualifier(admin, edition, etape, club))


def points_champion(en_base: Callable[..., Any], club: ClubTest) -> int:
    return int(
        en_base(
            lambda db: db.scalar(
                select(func.coalesce(func.sum(MouvementPoints.montant), 0)).where(
                    MouvementPoints.club_id == club.club.id, MouvementPoints.action == CHAMPION_GENIE
                )
            )
        )
    )


def journal(en_base: Callable[..., Any]) -> list[tuple[str, dict[str, Any]]]:
    lignes = en_base(
        lambda db: db.execute(
            select(JournalAudit.action, JournalAudit.details)
            .where(JournalAudit.action.like("genie_%"))
            .order_by(JournalAudit.quand)
        )
    )
    return [(action, details or {}) for action, details in lignes]


# Rencontres ----------------------------------------------------------------------------------------------------


def test_une_rencontre_entre_deux_clubs_valides(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest], en_base: Callable[..., Any]
) -> None:
    a, b = fabrique("alpha"), fabrique("beta")

    saisie = reussi(rencontre(chef, edition, "prefectorale", a, b, (120, 80), joue_le="2027-03-02"))

    assert (saisie["gagnant_id"], saisie["dre_code"], saisie["groupe"]) == (
        str(a.club.id),
        "grand-lome",
        "Golfe, zone 1",
    )
    assert (saisie["club_a"]["nom"], saisie["club_b"]["nom"]) == ("Club Santé alpha", "Club Santé beta")
    resultats = reussi(chef.get(f"{ADMIN}/editions/{edition['id']}/resultats"))
    assert [r["id"] for r in resultats["rencontres"]] == [saisie["id"]]
    a_jouer = {c["id"]: c["a_jouer"] for c in resultats["clubs"]}
    assert a_jouer == {str(a.club.id): "communale", str(b.club.id): None}
    assert journal(en_base)[-1] == (
        "genie_rencontre_saisie",
        {"etape": "prefectorale", "points": "120-80", "gagnant_id": str(a.club.id)},
    )


def test_pas_de_resultat_avant_la_cloture_des_inscriptions_et_le_coup_d_envoi(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest], en_base: Callable[..., Any]
) -> None:
    """Jusque-là, une fiche se corrige librement : un joueur parti se remplace avant que le club ne joue."""
    a, b = fabrique("alpha"), fabrique("beta")
    jour = aujourdhui()
    dates = (
        {"coup_envoi": datetime.now(UTC) + timedelta(days=1)},
        {"coup_envoi": None},
        {"inscriptions_au": jour, "coup_envoi": datetime.now(UTC) - timedelta(hours=1)},
    )
    for valeurs in dates:

        async def deplacer(db: AsyncSession, valeurs: dict[str, Any] = valeurs) -> None:
            await db.execute(update(Edition).where(Edition.id == UUID(edition["id"])).values(**valeurs))

        en_base(deplacer)
        refus = rencontre(chef, edition, "prefectorale", a, b)
        assert refus.status_code == 409
        assert "coup d'envoi" in refus.json()["detail"]
        assert qualifier(chef, edition, "communale", a).status_code == 409
        en_base(
            lambda db: db.execute(
                update(Edition)
                .where(Edition.id == UUID(edition["id"]))
                .values(inscriptions_au=jour - timedelta(days=1), coup_envoi=datetime.now(UTC) - timedelta(hours=1))
            )
        )
    reussi(rencontre(chef, edition, "prefectorale", a, b))


def test_deux_clubs_differents_et_valides(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest]
) -> None:
    a = fabrique("alpha")
    en_attente = fabrique("gamma", etat=EtatInscriptionGenie.envoyee)
    sans_fiche = fabrique("delta", etat=None)

    assert rencontre(chef, edition, "prefectorale", a, a).status_code == 422
    refus = rencontre(chef, edition, "prefectorale", a, en_attente)
    assert refus.status_code == 422
    assert "validée" in refus.json()["detail"]
    assert rencontre(chef, edition, "prefectorale", a, sans_fiche).status_code == 422
    assert rencontre(chef, edition, "prefectorale", a, en_attente, (-1, 3)).status_code == 422


def test_a_egalite_celui_qui_saisit_designe_le_gagnant(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest]
) -> None:
    a, b, c = fabrique("alpha"), fabrique("beta"), fabrique("gamma")

    refus = rencontre(chef, edition, "prefectorale", a, b, (100, 100))
    assert refus.status_code == 422
    assert "Égalité" in refus.json()["detail"]
    assert rencontre(chef, edition, "prefectorale", a, b, (100, 100), gagnant_id=str(c.club.id)).status_code == 422
    saisie = reussi(rencontre(chef, edition, "prefectorale", a, b, (100, 100), gagnant_id=str(b.club.id)))
    assert saisie["gagnant_id"] == str(b.club.id)
    # Hors égalité, le gagnant désigné ne compte pas : ce sont les points.
    c_gagne = reussi(rencontre(chef, edition, "prefectorale", c, fabrique("delta"), (90, 60), gagnant_id=None))
    assert c_gagne["gagnant_id"] == str(c.club.id)


def test_seul_un_qualifie_joue_letape_suivante(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest]
) -> None:
    a, b, c, d = (fabrique(p) for p in ("alpha", "beta", "gamma", "delta"))

    refus = rencontre(chef, edition, "communale", a, c)
    assert refus.status_code == 422
    assert "qualifié" in refus.json()["detail"]
    reussi(rencontre(chef, edition, "prefectorale", a, b))
    reussi(rencontre(chef, edition, "prefectorale", c, d))
    # Un club ne joue qu'une rencontre par étape.
    assert rencontre(chef, edition, "prefectorale", a, c).status_code == 409

    reussi(rencontre(chef, edition, "communale", a, c))
    assert rencontre(chef, edition, "communale", b, d).status_code == 422


def test_un_club_qualifie_sans_rencontre(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest], en_base: Callable[..., Any]
) -> None:
    a, b, seul = fabrique("alpha"), fabrique("beta"), fabrique("epsilon")
    reussi(rencontre(chef, edition, "prefectorale", a, b))

    assert qualifier(chef, edition, "prefectorale", seul).status_code == 422
    # Le perdant ne se qualifie pas sans rencontre.
    assert qualifier(chef, edition, "communale", b).status_code == 422
    qualification = reussi(qualifier(chef, edition, "communale", seul))
    assert qualifier(chef, edition, "communale", seul).status_code == 409
    assert journal(en_base)[-1][0] == "genie_qualification_ajoutee"

    # Qualifié pour la communale sans rencontre : il ne joue plus la préfectorale.
    assert rencontre(chef, edition, "prefectorale", seul, fabrique("zeta")).status_code == 409
    reussi(rencontre(chef, edition, "communale", a, seul))
    # Une qualification dont dépend une rencontre ne se retire pas.
    assert chef.delete(f"{ADMIN}/qualifications/{qualification['id']}").status_code == 409


def test_avant_la_nationale_les_clubs_sont_de_la_meme_dre(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest]
) -> None:
    lome, maritime = fabrique("alpha"), fabrique("mer", dre="maritime")

    refus = rencontre(chef, edition, "prefectorale", lome, maritime)
    assert refus.status_code == 422
    assert "DRE" in refus.json()["detail"]


def test_une_dre_saisit_ses_phases_et_pas_la_nationale(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    chef: Navigateur,
    edition: dict[str, Any],
    fabrique: Callable[..., ClubTest],
) -> None:
    a, b, mer1, mer2 = (
        fabrique("alpha"),
        fabrique("beta"),
        fabrique("mer", dre="maritime"),
        fabrique("vague", dre="maritime"),
    )
    lome = collaborateur(client, creer_collaborateur, "dre.lome", droits=TOUT, perimetre_dre="grand-lome")
    cote = collaborateur(client, creer_collaborateur, "dre.mer", droits=TOUT, perimetre_dre="maritime")

    saisie = reussi(rencontre(lome, edition, "prefectorale", a, b))
    assert rencontre(lome, edition, "prefectorale", mer1, mer2).status_code == 404
    assert (
        cote.patch(
            f"{ADMIN}/rencontres/{saisie['id']}", json={"version": saisie["version"], "points_a": 1, "points_b": 0}
        ).status_code
        == 404
    )
    assert supprimer(cote, saisie).status_code == 404
    reussi(rencontre(cote, edition, "prefectorale", mer1, mer2))
    # Chaque DRE ne voit que ses rencontres.
    vues = reussi(lome.get(f"{ADMIN}/editions/{edition['id']}/resultats"))
    assert [r["id"] for r in vues["rencontres"]] == [saisie["id"]]
    assert {c["id"] for c in vues["clubs"]} == {str(a.club.id), str(b.club.id)}

    finaliste, autre = fabrique("gamma"), fabrique("houle", dre="maritime")
    jusqua_la_finale(chef, edition, finaliste, autre)
    refus = rencontre(lome, edition, "finale", finaliste, autre)
    assert refus.status_code == 403
    assert qualifier(lome, edition, "demi", b).status_code == 403
    # La phase nationale saisie par le national : une DRE ne la corrige ni ne la supprime.
    finale = reussi(rencontre(chef, edition, "finale", finaliste, autre))
    correction = {"version": finale["version"], "points_a": 1, "points_b": 0}
    assert lome.patch(f"{ADMIN}/rencontres/{finale['id']}", json=correction).status_code == 403
    assert supprimer(lome, finale).status_code == 403
    # La qualification d'une autre DRE, même nationale, n'existe pas pour elle (404, pas 403).
    qualifs = reussi(chef.get(f"{ADMIN}/editions/{edition['id']}/resultats"))["qualifications"]
    de_la_mer = [q for q in qualifs if q["club"]["id"] == str(autre.club.id)]
    assert {q["etape"] for q in de_la_mer} >= {"communale", "finale"}
    for q in de_la_mer:
        assert lome.delete(f"{ADMIN}/qualifications/{q['id']}").status_code == 404
    assert lome.post(f"{ADMIN}/editions/{edition['id']}/clore", json={"version": 1}).status_code == 403


def test_une_correction_qui_change_le_gagnant_attend_la_suite(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest], en_base: Callable[..., Any]
) -> None:
    a, b, c, d = (fabrique(p) for p in ("alpha", "beta", "gamma", "delta"))
    premiere = reussi(rencontre(chef, edition, "prefectorale", a, b))
    reussi(rencontre(chef, edition, "prefectorale", c, d))
    suite = reussi(rencontre(chef, edition, "communale", a, c))

    url = f"{ADMIN}/rencontres/{premiere['id']}"
    refus = chef.patch(url, json={"version": premiere["version"], "points_a": 50, "points_b": 90})
    assert refus.status_code == 409
    assert "étape suivante" in refus.json()["detail"]
    assert supprimer(chef, premiere).status_code == 409
    # Le même gagnant, d'autres points : la correction passe.
    corrigee = reussi(chef.patch(url, json={"version": premiere["version"], "points_a": 130, "points_b": 80}))
    assert (corrigee["points_a"], corrigee["version"]) == (130, premiere["version"] + 1)
    assert chef.patch(url, json={"version": premiere["version"], "points_a": 1, "points_b": 0}).status_code == 409
    # Une suppression depuis une page périmée est refusée, comme une correction.
    assert supprimer(chef, premiere).status_code == 409

    assert supprimer(chef, suite).status_code == 204
    inversee = reussi(chef.patch(url, json={"version": corrigee["version"], "points_a": 50, "points_b": 90}))
    assert inversee["gagnant_id"] == str(b.club.id)
    actions = [action for action, _ in journal(en_base)]
    assert {"genie_rencontre_corrigee", "genie_rencontre_supprimee"} <= set(actions)


def test_la_nationale_compte_quatre_quarts_deux_demies_et_une_finale(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest]
) -> None:
    a, b, c, d = (fabrique(p) for p in ("alpha", "beta", "gamma", "delta"))
    jusqua_la_finale(chef, edition, a, b, c, d)

    reussi(rencontre(chef, edition, "finale", a, b))
    refus = rencontre(chef, edition, "finale", c, d)
    assert refus.status_code == 409
    assert "finale" in refus.json()["detail"]


def test_une_fiche_validee_ne_change_plus_quand_le_club_a_joue(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest], en_base: Callable[..., Any]
) -> None:
    a, b = fabrique("alpha"), fabrique("beta")
    reussi(rencontre(chef, edition, "prefectorale", a, b))
    fiche_a = reussi(a.encadrant.get(CLUB))["inscription"]

    renvoi = chef.post(
        f"{ADMIN}/inscriptions/{fiche_a['id']}/renvoyer",
        json={"version": fiche_a["version"], "motif": "Un titulaire a changé de classe."},
    )
    assert renvoi.status_code == 409
    assert "résultats" in renvoi.json()["detail"]
    # Les inscriptions sont closes : l'encadrant ne modifie plus sa fiche validée.
    assert a.encadrant.put(CLUB, json={**fiche(a), "version": fiche_a["version"]}).status_code == 409


# Champion et points --------------------------------------------------------------------------------------------


def test_la_finale_donne_200_points_au_champion_une_seule_fois(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    chef: Navigateur,
    edition: dict[str, Any],
    fabrique: Callable[..., ClubTest],
    en_base: Callable[..., Any],
) -> None:
    a, b = fabrique("alpha"), fabrique("beta")
    jusqua_la_finale(chef, edition, a, b)

    finale = reussi(rencontre(chef, edition, "finale", a, b, (150, 140)))
    assert reussi(chef.get(f"{ADMIN}/editions/{edition['id']}"))["champion"] == "Club Santé alpha"
    assert points_champion(en_base, a) == 200

    url = f"{ADMIN}/rencontres/{finale['id']}"
    finale = reussi(chef.patch(url, json={"version": finale["version"], "points_a": 160, "points_b": 140}))
    assert points_champion(en_base, a) == 200

    # Le gagnant change : les points passent à l'autre club, par une ligne d'annulation. Spec 079 : la correction est
    # celle d'un super-administrateur, qui vaut validation de la baisse.
    chef = collaborateur(client, creer_collaborateur, "super.genie", super_admin=True)
    finale = reussi(chef.patch(url, json={"version": finale["version"], "points_a": 100, "points_b": 140}))
    assert (points_champion(en_base, a), points_champion(en_base, b)) == (0, 200)
    assert reussi(chef.get(f"{ADMIN}/editions/{edition['id']}"))["champion"] == "Club Santé beta"
    lignes_a = en_base(
        lambda db: db.scalars(
            select(MouvementPoints.montant)
            .where(MouvementPoints.club_id == a.club.id, MouvementPoints.action == CHAMPION_GENIE)
            .order_by(MouvementPoints.cree_le)
        )
    )
    assert list(lignes_a) == [200, -200]

    # La finale retirée : plus de champion, plus de points.
    assert supprimer(chef, finale).status_code == 204
    assert points_champion(en_base, b) == 0
    assert reussi(chef.get(f"{ADMIN}/editions/{edition['id']}"))["champion"] is None


def test_une_edition_close_ne_change_plus(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest], en_base: Callable[..., Any]
) -> None:
    a, b = fabrique("alpha"), fabrique("beta")
    url = f"{ADMIN}/editions/{edition['id']}/clore"
    refus = chef.post(url, json={"version": edition["version"]})
    assert refus.status_code == 409
    assert "champion" in refus.json()["detail"]

    jusqua_la_finale(chef, edition, a, b)
    finale = reussi(rencontre(chef, edition, "finale", a, b))
    version = reussi(chef.get(f"{ADMIN}/editions/{edition['id']}"))["version"]
    close = reussi(chef.post(url, json={"version": version}))
    assert close["close_le"] is not None
    assert journal(en_base)[-1] == ("genie_edition_close", {"numero": edition["numero"], "champion_id": str(a.club.id)})

    assert (
        chef.patch(
            f"{ADMIN}/rencontres/{finale['id']}", json={"version": finale["version"], "points_a": 1, "points_b": 9}
        ).status_code
        == 409
    )
    assert supprimer(chef, finale).status_code == 409
    assert (
        chef.post(
            f"{ADMIN}/editions/{edition['id']}/primes",
            json={"eleve_id": str(a.eleves[0].id), "distinction": "Meilleur joueur"},
        ).status_code
        == 409
    )
    assert chef.post(url, json={"version": close["version"]}).status_code == 409
    assert points_champion(en_base, a) == 200


# Joueurs primés ------------------------------------------------------------------------------------------------


def test_les_joueurs_primes(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    creer_eleve: Callable[..., Any],
    chef: Navigateur,
    edition: dict[str, Any],
    fabrique: Callable[..., ClubTest],
    en_base: Callable[..., Any],
) -> None:
    a = fabrique("alpha")
    hors = creer_eleve("hors.edition", "Pas Inscrit")
    url = f"{ADMIN}/editions/{edition['id']}/primes"
    entree = {"eleve_id": str(a.eleves[2].id), "distinction": "Meilleur joueur de la finale", "rang": 1}

    # Sans réponse : le nom de l'élève ne se lit qu'avec le droit de consulter.
    assert chef.post(url, json=entree).status_code == 204
    prime = reussi(chef.get(url))["primes"][0]
    assert (prime["pseudonyme"], prime["club"]) == ("alphaJoueur 3", "Club Santé alpha")
    assert chef.post(url, json=entree).status_code == 409
    refus = chef.post(url, json={**entree, "eleve_id": str(hors.id)})
    assert refus.status_code == 422
    assert "inscrit" in refus.json()["detail"]
    lome = collaborateur(client, creer_collaborateur, "dre.lome", droits=TOUT, perimetre_dre="grand-lome")
    assert lome.post(url, json={**entree, "distinction": "Fair-play"}).status_code == 403
    # Une DRE ne voit que les primés et les candidats de sa région.
    mer = fabrique("mer", dre="maritime")
    assert chef.post(url, json={**entree, "eleve_id": str(mer.eleves[0].id)}).status_code == 204
    vue_dre = reussi(lome.get(url))
    assert [p["id"] for p in vue_dre["primes"]] == [prime["id"]]
    assert {c["eleve_id"] for c in vue_dre["candidats"]} == {str(e.id) for e in a.eleves}
    retire = next(p for p in reussi(chef.get(url))["primes"] if p["eleve_id"] == str(mer.eleves[0].id))
    assert chef.delete(f"{ADMIN}/primes/{retire['id']}").status_code == 204

    liste = reussi(chef.get(url))
    assert [p["id"] for p in liste["primes"]] == [prime["id"]]
    assert {c["eleve_id"] for c in liste["candidats"]} == {str(e.id) for e in a.eleves + mer.eleves}
    assert chef.delete(f"{ADMIN}/primes/{prime['id']}").status_code == 204
    assert reussi(chef.get(url))["primes"] == []
    actions = [action for action, _ in journal(en_base)]
    assert (actions.count("genie_prime_ajoute"), actions[-1]) == (2, "genie_prime_retire")


def test_sans_le_droit_de_modifier_on_ne_saisit_rien(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    edition: dict[str, Any],
    fabrique: Callable[..., ClubTest],
) -> None:
    a, b = fabrique("alpha"), fabrique("beta")
    lecteur = collaborateur(
        client,
        creer_collaborateur,
        "lecteur",
        droits={("tableau_de_bord", "consulter"), ("genie_imhotep", "consulter")},
    )

    assert rencontre(lecteur, edition, "prefectorale", a, b).status_code == 403
    assert qualifier(lecteur, edition, "communale", a).status_code == 403
    reussi(lecteur.get(f"{ADMIN}/editions/{edition['id']}/resultats"))


def test_le_journal_des_resultats_ne_garde_ni_nom_ni_contact(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest], en_base: Callable[..., Any]
) -> None:
    a, b = fabrique("alpha"), fabrique("beta")
    jusqua_la_finale(chef, edition, a, b)
    reussi(rencontre(chef, edition, "finale", a, b))
    prime = chef.post(
        f"{ADMIN}/editions/{edition['id']}/primes",
        json={"eleve_id": str(a.eleves[0].id), "distinction": "Meilleur joueur"},
    )
    assert prime.status_code == 204

    texte = str(journal(en_base))
    for interdit in ("Joueur", "Kodjo", "+228", "Club Santé"):
        assert interdit not in texte


def test_une_finale_corrigee_sans_super_administrateur_attend_la_baisse(
    chef: Navigateur, edition: dict[str, Any], fabrique: Callable[..., ClubTest], en_base: Callable[..., Any]
) -> None:
    a, b = fabrique("alpha"), fabrique("beta")
    jusqua_la_finale(chef, edition, a, b)
    finale = reussi(rencontre(chef, edition, "finale", a, b, (150, 140)))

    url = f"{ADMIN}/rencontres/{finale['id']}"
    reussi(chef.patch(url, json={"version": finale["version"], "points_a": 100, "points_b": 140}))

    # Le nouveau champion gagne aussitôt ; l'ancien garde ses points jusqu'à la validation de la baisse.
    assert reussi(chef.get(f"{ADMIN}/editions/{edition['id']}"))["champion"] == "Club Santé beta"
    assert (points_champion(en_base, a), points_champion(en_base, b)) == (200, 200)
    (demande,) = en_base(lambda db: db.scalars(select(DemandeValidation))).all()
    assert (demande.type, demande.cause, demande.club_id, demande.utilisateur_id) == (
        TypeDemande.baisse_points,
        CauseDemande.finale_corrigee,
        a.club.id,
        None,
    )
