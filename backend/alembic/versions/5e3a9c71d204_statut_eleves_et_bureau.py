"""élèves : date limite de la fiche ; clubs : postes du bureau (spec 053, ADR-0016)

Chaque élève existant a 15 jours à partir de cette migration pour compléter sa fiche. Les passations en attente sont
closes : les encadreurs désignent désormais le président. Le retour arrière ne les rouvre pas.

Revision ID: 5e3a9c71d204
Revises: 48e09ccc828b
Create Date: 2026-11-30

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "5e3a9c71d204"
down_revision: str | Sequence[str] | None = "48e09ccc828b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

POSTES = (
    "vice_president", "secretaire", "secretaire_adjoint", "tresorier", "tresorier_adjoint", "communication",
    "organisation",
)  # fmt: skip


def upgrade() -> None:
    op.add_column(
        "eleve",
        sa.Column(
            "fiche_avant_le",
            sa.DateTime(timezone=True),
            server_default=sa.text("now() + interval '15 days'"),
            nullable=False,
        ),
    )
    op.create_table(
        "poste_bureau",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("club_id", sa.Uuid(), nullable=False),
        sa.Column("adhesion_id", sa.Uuid(), nullable=False),
        sa.Column(
            "poste",
            sa.Enum(*POSTES, name="poste", native_enum=False, create_constraint=True, length=30),
            nullable=False,
        ),
        sa.Column("attribue_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("attribue_par", sa.Uuid(), nullable=True),
        sa.Column("retire_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retire_par", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["club_id"], ["club.id"], name="fk_poste_bureau_club_id_club", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["adhesion_id"], ["adhesion.id"], name="fk_poste_bureau_adhesion_id_adhesion", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["attribue_par"], ["utilisateur.id"], name="fk_poste_bureau_attribue_par_utilisateur", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["retire_par"], ["utilisateur.id"], name="fk_poste_bureau_retire_par_utilisateur", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_poste_bureau"),
    )
    en_cours = sa.text("retire_le IS NULL")
    op.create_index(
        "uq_poste_bureau_par_club", "poste_bureau", ["club_id", "poste"], unique=True, postgresql_where=en_cours
    )
    op.create_index(
        "uq_poste_bureau_par_adhesion", "poste_bureau", ["adhesion_id"], unique=True, postgresql_where=en_cours
    )
    op.execute(
        "UPDATE club_passation SET etat = 'refusee', decide_le = now(), version = version + 1, "
        "motif_refus = 'La présidence est maintenant décidée par les encadreurs du club.' "
        "WHERE etat IN ('en_attente_encadreur', 'en_attente')"
    )


def downgrade() -> None:
    op.drop_table("poste_bureau")
    op.drop_column("eleve", "fiche_avant_le")
