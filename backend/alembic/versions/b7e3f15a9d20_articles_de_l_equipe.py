"""articles de l'équipe et article à la une (spec 061)

Les articles de l'équipe sont des contenus de type `article_equipe` : aucune contrainte de `contenu` ne change (ni club,
ni parent, une adresse à la publication). Seule la une demande une table, d'une seule ligne.

Revision ID: b7e3f15a9d20
Revises: a6f2d81c3e47
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7e3f15a9d20"
down_revision: str | Sequence[str] | None = "a6f2d81c3e47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "article_a_la_une",
        sa.Column("id", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("contenu_id", sa.Uuid(), nullable=False),
        sa.Column("choisi_par_id", sa.Uuid(), nullable=True),
        sa.Column("choisi_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("id = 1", name=op.f("ck_article_a_la_une_ligne_unique")),
        sa.ForeignKeyConstraint(
            ["contenu_id"], ["contenu.id"], name=op.f("fk_article_a_la_une_contenu_id_contenu"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["choisi_par_id"],
            ["utilisateur.id"],
            name=op.f("fk_article_a_la_une_choisi_par_id_utilisateur"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_article_a_la_une")),
        sa.UniqueConstraint("contenu_id", name=op.f("uq_article_a_la_une_contenu_id")),
    )


def downgrade() -> None:
    op.drop_table("article_a_la_une")
