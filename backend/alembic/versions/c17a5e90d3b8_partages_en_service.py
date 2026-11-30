"""partages en service

Spec 044 : les partages et republications vérifiés créditent des points depuis leur livraison, mais le barème les disait
encore « Pas encore utilisée ». Une étiquette seulement : ni les montants ni les points gagnés ne changent.

Revision ID: c17a5e90d3b8
Revises: 8d2f4b6a91c3
Create Date: 2026-11-30

"""

from collections.abc import Sequence

from alembic import op

revision: str = "c17a5e90d3b8"
down_revision: str | Sequence[str] | None = "8d2f4b6a91c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EN_SERVICE = (
    "UPDATE bareme SET en_service = {valeur} WHERE code IN "
    "('eleve.partage', 'eleve.republication', 'encadreur.partage', 'encadreur.republication')"
)


def upgrade() -> None:
    op.execute(EN_SERVICE.format(valeur="true"))


def downgrade() -> None:
    op.execute(EN_SERVICE.format(valeur="false"))
