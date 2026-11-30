"""annonce du site officiel

Spec 054 : sur la preprod, une annonce peut remplacer la bêta pour envoyer les utilisateurs vers le site officiel.

Revision ID: 8d2f4b6a91c3
Revises: 5e3a9c71d204
Create Date: 2026-11-30

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "8d2f4b6a91c3"
down_revision: str | Sequence[str] | None = "5e3a9c71d204"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CLE = "fk_etat_site_annonce_par_id_utilisateur"


def upgrade() -> None:
    op.add_column(
        "etat_site", sa.Column("annonce_active", sa.Boolean(), server_default=sa.text("false"), nullable=False)
    )
    op.add_column("etat_site", sa.Column("annonce_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column("etat_site", sa.Column("annonce_par_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(op.f(CLE), "etat_site", "utilisateur", ["annonce_par_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint(op.f(CLE), "etat_site", type_="foreignkey")
    op.drop_column("etat_site", "annonce_par_id")
    op.drop_column("etat_site", "annonce_le")
    op.drop_column("etat_site", "annonce_active")
