"""Brouillon de l'équipe sur un contenu retiré du site (spec 074).

Une seule colonne, fausse par défaut : la version précédente de l'API l'ignore. Pendant un retour arrière, seul
effet : sur un contenu retiré qui a eu un brouillon de l'équipe (en cours ou abandonné), l'auteur et la file de
modération verraient ce brouillon comme sa dernière version.

Revision ID: dbb7c9389aa1
Revises: 5d9a58ae4db0
Create Date: 2026-12-10 14:06:31.099732

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dbb7c9389aa1"
down_revision: str | Sequence[str] | None = "5d9a58ae4db0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "version_contenu", sa.Column("par_equipe", sa.Boolean(), server_default=sa.text("false"), nullable=False)
    )


def downgrade() -> None:
    op.drop_column("version_contenu", "par_equipe")
