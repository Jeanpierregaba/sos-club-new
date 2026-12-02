"""catalogue complet des droits (spec 060)

« Cartes : modifier » devient le droit de suspendre une carte, jusque-là couvert par « Inscrits : modifier ». Personne
ne gagne ni ne perd d'accès :
- une ligne « Cartes : modifier » sans « Inscrits : modifier » n'ouvrait rien (module « à venir ») : elle est retirée ;
- chaque rôle et chaque collaborateur qui a « Inscrits : modifier » reçoit « Cartes : modifier » ;
- « Cartes : consulter » n'a jamais rien ouvert et sort du catalogue : ses lignes sont retirées.
Un rôle qui n'avait que des droits de cartes garderait zéro droit, ce qu'un rôle ne peut pas : il reçoit, avec ceux qui
le suivent, « Tableau de bord : consulter ». Les modules de l'activité, de la maintenance et du référentiel ne sont
donnés à personne.

Revision ID: a6f2d81c3e47
Revises: c41d9e7a2f58
Create Date: 2026-12-02

"""

from collections.abc import Sequence

from alembic import op

revision: str = "a6f2d81c3e47"
down_revision: str | Sequence[str] | None = "c41d9e7a2f58"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (table, colonne du titulaire) : les droits effectifs, puis ceux des rôles.
TABLES = (("permission", "collaborateur_id"), ("permission_role", "role_id"))


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("LOCK TABLE role_collaborateur, collaborateur, permission, permission_role IN EXCLUSIVE MODE")
    # Les rôles qui ont des droits avant : seuls ceux-là peuvent se retrouver vides.
    op.execute(
        "CREATE TEMPORARY TABLE roles_avec_droits ON COMMIT DROP AS SELECT DISTINCT role_id FROM permission_role"
    )
    for table, titulaire in TABLES:
        op.execute(
            f"DELETE FROM {table} t WHERE t.module = 'cartes' AND t.action = 'modifier' AND NOT EXISTS ("
            f"SELECT 1 FROM {table} i WHERE i.{titulaire} = t.{titulaire} "
            "AND i.module = 'inscrits' AND i.action = 'modifier')"
        )
        op.execute(
            f"INSERT INTO {table} ({titulaire}, module, action) "
            f"SELECT {titulaire}, 'cartes', 'modifier' FROM {table} "
            "WHERE module = 'inscrits' AND action = 'modifier' "
            "ON CONFLICT DO NOTHING"
        )
        op.execute(f"DELETE FROM {table} WHERE module = 'cartes' AND action = 'consulter'")
    vides = "SELECT role_id FROM roles_avec_droits r WHERE NOT EXISTS (SELECT 1 FROM permission_role p WHERE p.role_id = r.role_id)"
    op.execute(
        "INSERT INTO permission (collaborateur_id, module, action) "
        f"SELECT id, 'tableau_de_bord', 'consulter' FROM collaborateur WHERE NOT sur_mesure AND role_id IN ({vides}) "
        "ON CONFLICT DO NOTHING"
    )
    op.execute(
        f"INSERT INTO permission_role (role_id, module, action) SELECT role_id, 'tableau_de_bord', 'consulter' FROM ({vides}) v"
    )


def downgrade() -> None:
    # Avant la 060, « Cartes : modifier » n'ouvrait rien : le retirer ne change aucun accès. « Cartes : consulter » n'est
    # pas recréé.
    for table, _ in TABLES:
        op.execute(f"DELETE FROM {table} WHERE module = 'cartes'")
