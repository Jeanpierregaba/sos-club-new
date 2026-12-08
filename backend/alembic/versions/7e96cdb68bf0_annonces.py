"""annonces

Spec 069 (ADR-0021) : les annonces en popup, une image affichée sur le site pendant une période. Uniquement une
création de table.

Revision ID: 7e96cdb68bf0
Revises: 52e45323c303
Create Date: 2026-12-08

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "7e96cdb68bf0"
down_revision: str | Sequence[str] | None = "52e45323c303"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "annonce",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("titre", sa.String(length=120), nullable=False),
        sa.Column("texte_alternatif", sa.String(length=300), nullable=False),
        sa.Column("lien", sa.String(length=500), nullable=True),
        sa.Column("debut", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fin", sa.DateTime(timezone=True), nullable=False),
        sa.Column("image_grande", sa.String(length=120), nullable=False),
        sa.Column("image_vignette", sa.String(length=120), nullable=False),
        sa.Column("cree_par", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("modifie_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("fin > debut", name=op.f("ck_annonce_periode_valide")),
        sa.ForeignKeyConstraint(
            ["cree_par"], ["utilisateur.id"], name=op.f("fk_annonce_cree_par_utilisateur"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_annonce")),
    )
    op.create_index("ix_annonce_debut_fin", "annonce", ["debut", "fin"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_annonce_debut_fin", table_name="annonce")
    op.drop_table("annonce")
