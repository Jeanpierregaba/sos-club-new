"""Recherche sans accents dans le journal d'audit (spec 076).

L'extension `unaccent`, fournie avec PostgreSQL. Aucune table ne change : la version précédente de l'API l'ignore.

Revision ID: a7c31e5f0b76
Revises: dbb7c9389aa1
Create Date: 2026-12-18 10:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

revision: str = "a7c31e5f0b76"
down_revision: str | Sequence[str] | None = "dbb7c9389aa1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS unaccent")
