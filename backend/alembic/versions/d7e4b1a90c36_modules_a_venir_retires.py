"""modules « à venir » retirés du catalogue

« Récompenses » et « Notifications et assistance » étaient annoncés dans la grille des droits sans qu'aucune route ne
les serve : ils sortent du catalogue, et leurs lignes de droits, qui n'ouvraient rien, sont retirées. Personne ne perd
d'accès. Un rôle qui n'avait que ces droits garderait zéro droit, ce qu'un rôle ne peut pas : il reçoit, avec ceux qui le
suivent, « Tableau de bord : consulter », comme dans la migration de la spec 060.

Revision ID: d7e4b1a90c36
Revises: c5d8e2f71a94
Create Date: 2026-12-04

"""

from collections.abc import Sequence

from alembic import op

revision: str = "d7e4b1a90c36"
down_revision: str | Sequence[str] | None = "c5d8e2f71a94"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MODULES_RETIRES = "('recompenses', 'notifications')"
TABLES = ("permission", "permission_role")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("LOCK TABLE role_collaborateur, collaborateur, permission, permission_role IN EXCLUSIVE MODE")
    op.execute(
        "CREATE TEMPORARY TABLE roles_avant_retrait ON COMMIT DROP AS SELECT DISTINCT role_id FROM permission_role"
    )
    for table in TABLES:
        op.execute(f"DELETE FROM {table} WHERE module IN {MODULES_RETIRES}")
    vides = "SELECT role_id FROM roles_avant_retrait r WHERE NOT EXISTS (SELECT 1 FROM permission_role p WHERE p.role_id = r.role_id)"
    op.execute(
        "INSERT INTO permission (collaborateur_id, module, action) "
        f"SELECT id, 'tableau_de_bord', 'consulter' FROM collaborateur WHERE NOT sur_mesure AND role_id IN ({vides}) "
        "ON CONFLICT DO NOTHING"
    )
    op.execute(
        f"INSERT INTO permission_role (role_id, module, action) SELECT role_id, 'tableau_de_bord', 'consulter' FROM ({vides}) v"
    )
    # Toutes les migrations passent dans une même transaction : la table ne doit pas gêner une suivante.
    op.execute("DROP TABLE roles_avant_retrait")


def downgrade() -> None:
    # Ces droits n'ouvraient rien : ils ne sont pas recréés.
    pass
