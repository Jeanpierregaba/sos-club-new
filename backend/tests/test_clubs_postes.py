"""Intitulés des postes du bureau (spec 072) : accord, axes, ordre."""

import pytest

from app.clubs import postes
from app.clubs.models import Poste
from app.comptes.models import Sexe

AXES = {1: "Génie Imhotep", 3: "Production TV et médias"}


def test_le_bureau_compte_vingt_postes_et_un_president() -> None:
    assert len(postes.ATTRIBUABLES) == 20
    assert postes.ATTRIBUABLES[0] is Poste.vice_president
    assert postes.ATTRIBUABLES[-1] is Poste.conseiller
    assert not postes.ANCIENS & set(postes.ATTRIBUABLES)
    assert [postes.groupe(p).value for p in postes.ATTRIBUABLES].count("coordination") == 14
    # Chaque axe : le coordonnateur puis son adjoint.
    assert postes.ATTRIBUABLES[5:7] == [Poste.coordonnateur_axe_1, Poste.coordonnateur_adjoint_axe_1]


@pytest.mark.parametrize(
    ("poste", "sexe", "attendu"),
    [
        (None, Sexe.feminin, "Présidente"),
        (None, None, "Président/e"),
        (Poste.tresorier_general, Sexe.feminin, "Trésorière générale"),
        (Poste.tresorier_general_adjoint, Sexe.masculin, "Trésorier général adjoint"),
        (Poste.secretaire_general_adjoint, None, "Secrétaire général/e adjoint/e"),
        (Poste.vice_president, Sexe.feminin, "Vice-présidente"),
        (Poste.conseiller, Sexe.feminin, "Conseillère"),
        (Poste.coordonnateur_axe_1, Sexe.masculin, "Coordonnateur Axe 1 · Génie Imhotep"),
        (Poste.coordonnateur_adjoint_axe_3, Sexe.feminin, "Coordonnatrice adjointe Axe 3 · Production TV et médias"),
        (Poste.coordonnateur_adjoint_axe_3, None, "Coordonnateur/trice adjoint/e Axe 3 · Production TV et médias"),
        # Axe absent ou désactivé : le numéro seul.
        (Poste.coordonnateur_axe_7, Sexe.feminin, "Coordonnatrice Axe 7"),
    ],
)
def test_lintitule_saccorde_au_sexe_et_nomme_laxe(poste: Poste | None, sexe: Sexe | None, attendu: str) -> None:
    assert postes.intitule(poste, sexe, AXES) == attendu


def test_le_rang_suit_lordre_du_bureau() -> None:
    assert postes.rang(None) == 0
    assert postes.rang(Poste.vice_president) == 1
    assert postes.rang(Poste.conseiller) == 20
    assert postes.rang(Poste.communication) == 21
    assert postes.en_phrase("Trésorière générale") == "trésorière générale"
