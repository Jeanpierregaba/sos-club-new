"""Établissement précédent d'un encadrant qui change d'établissement (spec 077).

Colonne facultative, vide pour les comptes existants : la version précédente de l'API l'ignore.

Revision ID: cbd50bc11bd4
Revises: a7c31e5f0b76
Create Date: 2026-12-19 10:17:25.472228

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "cbd50bc11bd4"
down_revision: str | Sequence[str] | None = "a7c31e5f0b76"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX = "ix_encadreur_etablissement_precedent_id"
CLE = "fk_encadreur_etablissement_precedent_id_etablissement"


def upgrade() -> None:
    op.add_column("encadreur", sa.Column("etablissement_precedent_id", sa.Uuid(), nullable=True))
    op.create_index(INDEX, "encadreur", ["etablissement_precedent_id"])
    op.create_foreign_key(
        CLE, "encadreur", "etablissement", ["etablissement_precedent_id"], ["id"], ondelete="RESTRICT"
    )


def downgrade() -> None:
    op.drop_constraint(CLE, "encadreur", type_="foreignkey")
    op.drop_index(INDEX, table_name="encadreur")
    op.drop_column("encadreur", "etablissement_precedent_id")
