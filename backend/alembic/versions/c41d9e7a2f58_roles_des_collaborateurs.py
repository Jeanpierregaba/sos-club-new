"""rôles des collaborateurs (spec 059)

Les rôles deviennent des données. Non destructive : aucun droit effectif (`permission`) n'est touché. Un collaborateur
dont les droits égalent ceux de son rôle de départ le suit ; les autres sont sur mesure.

Revision ID: c41d9e7a2f58
Revises: e2c8a5f0b631
Create Date: 2026-12-01

"""

from collections.abc import Sequence
from uuid import uuid7

import sqlalchemy as sa

from alembic import op

revision: str = "c41d9e7a2f58"
down_revision: str | Sequence[str] | None = "e2c8a5f0b631"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACTIONS = ("consulter", "creer", "modifier", "soumettre", "approuver", "depublier", "exporter")
TOUT = "approuver consulter creer depublier modifier soumettre"
PREPARER = "consulter creer modifier soumettre"

# Figés ici, sans importer le catalogue : une migration ne change pas quand le code change.
ROLES: list[tuple[str, str, str, dict[str, str]]] = [
    (
        "admin_national",
        "Administrateur national",
        "administrateur national",
        {
            "agenda": TOUT,
            "bibliotheque": TOUT,
            "cartes": "consulter modifier",
            "clubs": "approuver consulter creer modifier",
            "contenus": TOUT,
            "encadreurs": "approuver consulter",
            "fiches_eleves": "consulter",
            "forums": "consulter modifier",
            "inscrits": "consulter exporter modifier",
            "journal": "consulter",
            "moderation": "approuver consulter depublier",
            "notifications": "consulter modifier",
            "partages": "approuver",
            "points": "consulter modifier",
            "quiz": TOUT,
            "rapports": "consulter exporter",
            "recompenses": "approuver consulter",
            "statistiques": "consulter exporter",
            "tableau_de_bord": "consulter",
        },
    ),
    (
        "moderateur",
        "Modérateur éditorial",
        "moderateur editorial",
        {
            "contenus": "consulter",
            "forums": "consulter modifier",
            "moderation": "approuver consulter depublier",
            "partages": "approuver",
            "rapports": "consulter",
            "tableau_de_bord": "consulter",
        },
    ),
    (
        "gestionnaire_contenus",
        "Gestionnaire de contenus",
        "gestionnaire de contenus",
        {"bibliotheque": PREPARER, "contenus": PREPARER, "tableau_de_bord": "consulter"},
    ),
    (
        "gestionnaire_pedagogique",
        "Gestionnaire pédagogique",
        "gestionnaire pedagogique",
        {"bibliotheque": PREPARER, "quiz": PREPARER, "tableau_de_bord": "consulter"},
    ),
    (
        "gestionnaire_clubs",
        "Gestionnaire des clubs et DRE",
        "gestionnaire des clubs et dre",
        {
            "clubs": "approuver consulter creer modifier",
            "encadreurs": "approuver consulter",
            "statistiques": "consulter",
            "tableau_de_bord": "consulter",
        },
    ),
    (
        "gestionnaire_agenda",
        "Gestionnaire de l'agenda et des campagnes",
        "gestionnaire de l'agenda et des campagnes",
        {"agenda": TOUT, "moderation": "approuver consulter", "tableau_de_bord": "consulter"},
    ),
    ("analyste", "Analyste", "analyste", {"statistiques": "consulter exporter", "tableau_de_bord": "consulter"}),
]


def _date(nom: str, *, maintenant: bool = False) -> sa.Column:
    defaut = sa.text("now()") if maintenant else None
    return sa.Column(nom, sa.DateTime(timezone=True), server_default=defaut, nullable=not maintenant)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    role = op.create_table(
        "role_collaborateur",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(30), nullable=True),
        sa.Column("nom", sa.String(100), nullable=False),
        sa.Column("nom_normalise", sa.String(100), nullable=False),
        sa.Column("description", sa.String(300), nullable=True),
        sa.Column("actif", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        _date("cree_le", maintenant=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_role_collaborateur")),
        sa.UniqueConstraint("code", name=op.f("uq_role_collaborateur_code")),
        sa.UniqueConstraint("nom_normalise", name=op.f("uq_role_collaborateur_nom_normalise")),
    )
    permission = op.create_table(
        "permission_role",
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("module", sa.String(30), nullable=False),
        sa.Column(
            "action",
            sa.Enum(*ACTIONS, name="action", native_enum=False, create_constraint=True, length=30),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["role_collaborateur.id"],
            name=op.f("fk_permission_role_role_id_role_collaborateur"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("role_id", "module", "action", name=op.f("pk_permission_role")),
    )
    op.create_table(
        "changement_email",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("collaborateur_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("jeton_hash", sa.String(64), nullable=False),
        sa.Column("expire_le", sa.DateTime(timezone=True), nullable=False),
        _date("confirme_le"),
        _date("annule_le"),
        _date("cree_le", maintenant=True),
        sa.CheckConstraint(
            "confirme_le IS NULL OR annule_le IS NULL", name=op.f("ck_changement_email_confirme_ou_annule")
        ),
        sa.ForeignKeyConstraint(
            ["collaborateur_id"],
            ["collaborateur.id"],
            name=op.f("fk_changement_email_collaborateur_id_collaborateur"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_changement_email")),
        sa.UniqueConstraint("jeton_hash", name=op.f("uq_changement_email_jeton_hash")),
    )
    op.create_index(op.f("ix_changement_email_collaborateur_id"), "changement_email", ["collaborateur_id"])
    op.create_index(
        "uq_changement_email_ouvert",
        "changement_email",
        ["collaborateur_id"],
        unique=True,
        postgresql_where=sa.text("confirme_le IS NULL AND annule_le IS NULL"),
    )
    op.add_column("collaborateur", sa.Column("role_id", sa.Uuid(), nullable=True))
    op.add_column(
        "collaborateur", sa.Column("sur_mesure", sa.Boolean(), server_default=sa.text("true"), nullable=False)
    )
    op.add_column("collaborateur", sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False))
    op.add_column("collaborateur", _date("email_change_le"))
    op.add_column("collaborateur", _date("double_auth_reinitialisee_le"))
    op.create_foreign_key(
        op.f("fk_collaborateur_role_id_role_collaborateur"),
        "collaborateur",
        "role_collaborateur",
        ["role_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f("ix_collaborateur_role_id"), "collaborateur", ["role_id"])
    op.create_check_constraint(
        op.f("ck_collaborateur_sans_role_sur_mesure"), "collaborateur", "role_id IS NOT NULL OR sur_mesure"
    )

    for code, nom, normalise, droits in ROLES:
        identifiant = uuid7()
        op.bulk_insert(role, [{"id": identifiant, "code": code, "nom": nom, "nom_normalise": normalise}])
        op.bulk_insert(
            permission,
            [
                {"role_id": identifiant, "module": module, "action": action}
                for module, actions in droits.items()
                for action in actions.split()
            ],
        )
    # Un super-administrateur n'a pas de rôle : il a tous les droits.
    op.execute(
        "UPDATE collaborateur c SET role_id = r.id FROM role_collaborateur r "
        "WHERE r.code = c.role_depart AND NOT c.super_admin"
    )
    op.execute(
        """
        UPDATE collaborateur c SET sur_mesure = false
        WHERE c.role_id IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM utilisateur u WHERE u.id = c.utilisateur_id AND u.statut = 'revoque')
          AND NOT EXISTS (
            (SELECT module, action FROM permission WHERE collaborateur_id = c.id
             EXCEPT SELECT module, action FROM permission_role WHERE role_id = c.role_id)
            UNION ALL
            (SELECT module, action FROM permission_role WHERE role_id = c.role_id
             EXCEPT SELECT module, action FROM permission WHERE collaborateur_id = c.id))
        """
    )


def downgrade() -> None:
    # Les droits effectifs restent dans `permission` : seuls les rôles et les demandes d'adresse disparaissent.
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.drop_constraint(op.f("ck_collaborateur_sans_role_sur_mesure"), "collaborateur", type_="check")
    op.drop_constraint(op.f("fk_collaborateur_role_id_role_collaborateur"), "collaborateur", type_="foreignkey")
    op.drop_index(op.f("ix_collaborateur_role_id"), table_name="collaborateur")
    for colonne in ("double_auth_reinitialisee_le", "email_change_le", "version", "sur_mesure", "role_id"):
        op.drop_column("collaborateur", colonne)
    op.drop_table("changement_email")
    op.drop_table("permission_role")
    op.drop_table("role_collaborateur")
