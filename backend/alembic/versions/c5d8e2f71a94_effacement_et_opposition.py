"""effacement des comptes et opposition aux classements publics (spec 063)

Aucune donnée n'est supprimée : deux statuts s'ajoutent à la contrainte du statut, l'e-mail devient facultatif pour un
compte effacé, et trois colonnes nullables ou à valeur par défaut s'ajoutent à `utilisateur`.

Revision ID: c5d8e2f71a94
Revises: b7e3f15a9d20
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c5d8e2f71a94"
down_revision: str | Sequence[str] | None = "b7e3f15a9d20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUTS = "statut IN ('actif', 'suspendu', 'revoque', 'effacement', 'efface')"
STATUTS_AVANT = "statut IN ('actif', 'suspendu', 'revoque')"
EMAIL = "email IS NOT NULL OR role IN ('eleve', 'invite') OR statut = 'efface'"
EMAIL_AVANT = "email IS NOT NULL OR role IN ('eleve', 'invite')"


def upgrade() -> None:
    op.add_column("utilisateur", sa.Column("effacement_prevu_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column("utilisateur", sa.Column("efface_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "utilisateur",
        sa.Column("masquer_des_classements", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.drop_constraint(op.f("ck_utilisateur_statut"), "utilisateur", type_="check")
    op.create_check_constraint(op.f("ck_utilisateur_statut"), "utilisateur", STATUTS)
    op.drop_constraint(op.f("ck_utilisateur_email_obligatoire_sauf_eleve"), "utilisateur", type_="check")
    op.create_check_constraint(op.f("ck_utilisateur_email_obligatoire_sauf_eleve"), "utilisateur", EMAIL)
    # La tâche quotidienne ne lit que les demandes en cours.
    op.create_index(
        "ix_utilisateur_effacement_prevu_le",
        "utilisateur",
        ["effacement_prevu_le"],
        postgresql_where=sa.text("statut = 'effacement'"),
    )


def downgrade() -> None:
    # Revenir en arrière n'est possible que sans compte en délai ni effacé : la contrainte d'origine les refuse.
    op.drop_index("ix_utilisateur_effacement_prevu_le", table_name="utilisateur")
    op.drop_constraint(op.f("ck_utilisateur_email_obligatoire_sauf_eleve"), "utilisateur", type_="check")
    op.create_check_constraint(op.f("ck_utilisateur_email_obligatoire_sauf_eleve"), "utilisateur", EMAIL_AVANT)
    op.drop_constraint(op.f("ck_utilisateur_statut"), "utilisateur", type_="check")
    op.create_check_constraint(op.f("ck_utilisateur_statut"), "utilisateur", STATUTS_AVANT)
    op.drop_column("utilisateur", "masquer_des_classements")
    op.drop_column("utilisateur", "efface_le")
    op.drop_column("utilisateur", "effacement_prevu_le")
