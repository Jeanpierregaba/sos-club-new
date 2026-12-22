"""index des demandes et des places (spec 079) : seulement des index, rien n'est supprimé ni réécrit

Revision ID: f517940c38b2
Revises: cbc32ab4fe98
Create Date: 2026-12-22 09:32:39.855247

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f517940c38b2"
down_revision: str | Sequence[str] | None = "cbc32ab4fe98"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_demande_validation_club_id",
        "demande_validation",
        ["club_id"],
        postgresql_where=sa.text("club_id IS NOT NULL"),
    )
    op.create_index(
        "ix_demande_validation_etablissement_id",
        "demande_validation",
        ["etablissement_id"],
        postgresql_where=sa.text("etablissement_id IS NOT NULL"),
    )
    op.create_index(
        "ix_place_classement_club_fige_id",
        "place_classement",
        ["club_fige_id"],
        postgresql_where=sa.text("club_fige_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_place_classement_club_fige_id", table_name="place_classement")
    op.drop_index("ix_demande_validation_etablissement_id", table_name="demande_validation")
    op.drop_index("ix_demande_validation_club_id", table_name="demande_validation")
