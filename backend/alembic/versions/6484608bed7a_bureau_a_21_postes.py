"""clubs : bureau à 21 postes (spec 072, ADR-0016)

Le secrétaire et le trésorier deviennent secrétaire général et trésorier général, adjoints compris : leurs titulaires
restent en place. Les postes « communication » et « organisation » sont retirés : leurs titulaires redeviennent simples
membres et reçoivent une notification ; l'historique garde les lignes. La contrainte accepte les nouveaux postes.

Le retour arrière rend leurs anciens codes aux quatre postes renommés et efface les lignes des postes créés ici, que
l'ancienne contrainte refuserait ; il ne réattribue pas les postes retirés.

Revision ID: 6484608bed7a
Revises: 7e96cdb68bf0
Create Date: 2026-12-09

"""

from collections.abc import Sequence

from alembic import op

revision: str = "6484608bed7a"
down_revision: str | None = "7e96cdb68bf0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ANCIENS = ("communication", "organisation")
RENOMMES = {
    "secretaire": "secretaire_general",
    "secretaire_adjoint": "secretaire_general_adjoint",
    "tresorier": "tresorier_general",
    "tresorier_adjoint": "tresorier_general_adjoint",
}
AVANT = ("vice_president", *RENOMMES, *ANCIENS)
APRES = (
    "vice_president", *RENOMMES.values(),
    *(f"{role}_axe_{n}" for n in range(1, 8) for role in ("coordonnateur", "coordonnateur_adjoint")),
    "conseiller", *ANCIENS,
)  # fmt: skip
CONTRAINTE = "ck_poste_bureau_poste"


def _contrainte(postes: Sequence[str]) -> None:
    liste = ", ".join(f"'{p}'" for p in postes)
    op.create_check_constraint(op.f(CONTRAINTE), "poste_bureau", f"poste IN ({liste})")


def _renommer(correspondance: dict[str, str]) -> None:
    for ancien, nouveau in correspondance.items():
        op.execute(f"UPDATE poste_bureau SET poste = '{nouveau}' WHERE poste = '{ancien}'")


def upgrade() -> None:
    op.drop_constraint(op.f(CONTRAINTE), "poste_bureau", type_="check")
    _renommer(RENOMMES)
    _contrainte(APRES)
    op.execute(
        """
        INSERT INTO notification (id, utilisateur_id, type, titre, message, lien)
        SELECT uuidv7(), adhesion.eleve_id, 'club_poste', 'Le bureau de ' || club.nom || ' change',
               CASE poste_bureau.poste
                   WHEN 'communication' THEN 'Le poste de chargé de communication'
                   ELSE 'Le poste de chargé de l''organisation'
               END || ' n''existe plus. Un encadrant de ton club pourra te confier un des nouveaux postes du bureau.',
               '/mon-club'
        FROM poste_bureau
        JOIN adhesion ON adhesion.id = poste_bureau.adhesion_id
        JOIN club ON club.id = poste_bureau.club_id
        WHERE poste_bureau.poste IN ('communication', 'organisation') AND poste_bureau.retire_le IS NULL
        """
    )
    op.execute(
        "UPDATE poste_bureau SET retire_le = now() "
        "WHERE poste IN ('communication', 'organisation') AND retire_le IS NULL"
    )


def downgrade() -> None:
    op.drop_constraint(op.f(CONTRAINTE), "poste_bureau", type_="check")
    _renommer({nouveau: ancien for ancien, nouveau in RENOMMES.items()})
    liste = ", ".join(f"'{p}'" for p in AVANT)
    op.execute(f"DELETE FROM poste_bureau WHERE poste NOT IN ({liste})")
    _contrainte(AVANT)
