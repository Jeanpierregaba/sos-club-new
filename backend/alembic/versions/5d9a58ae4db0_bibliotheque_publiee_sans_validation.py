"""Bibliothèque publiée sans validation (spec 073).

Un document « soumis » redevient brouillon : rien ne part en ligne sans un clic sur « Publier ». L'état « soumis »
disparaît, et le droit « Bibliothèque : soumettre » est retiré des rôles et des collaborateurs. Un rôle qui n'avait que
ce droit garderait zéro droit, ce qu'un rôle ne peut pas : il reçoit, avec ceux qui le suivent, « Tableau de bord :
consulter », comme dans la migration des modules « à venir ».

Compatibilité avec la version précédente de l'API (retour arrière du déploiement, qui ne lance pas les migrations) :
la contrainte « publiée complète » ne change pas, car chaque publication écrit un validateur neutre
(`VALIDATEUR_NEUTRE`), que l'ancienne version lit encore. Seule l'action « Soumettre » de l'ancienne version échoue
pendant un retour arrière, l'état « soumis » n'étant plus admis ; le reste de la bibliothèque fonctionne.

Le downgrade remet l'état « soumis » dans la contrainte ; il ne rend ni les documents soumis ni les droits retirés.

Revision ID: 5d9a58ae4db0
Revises: 6484608bed7a
Create Date: 2026-12-09 12:39:36.379292

"""

from collections.abc import Sequence

from alembic import op

revision: str = "5d9a58ae4db0"
down_revision: str | Sequence[str] | None = "6484608bed7a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ETATS_AVANT = "'brouillon', 'soumis', 'publie', 'depublie'"
ETATS_APRES = "'brouillon', 'publie', 'depublie'"


def _etats(etats: str) -> None:
    op.drop_constraint(op.f("ck_ressource_etat"), "ressource", type_="check")
    op.create_check_constraint(op.f("ck_ressource_etat"), "ressource", f"etat IN ({etats})")


def upgrade() -> None:
    op.execute("UPDATE ressource SET etat = 'brouillon' WHERE etat = 'soumis'")
    _etats(ETATS_APRES)

    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("LOCK TABLE role_collaborateur, collaborateur, permission, permission_role IN EXCLUSIVE MODE")
    op.execute(
        "CREATE TEMPORARY TABLE roles_avant_soumettre ON COMMIT DROP AS SELECT DISTINCT role_id FROM permission_role"
    )
    for table in ("permission", "permission_role"):
        op.execute(f"DELETE FROM {table} WHERE module = 'bibliotheque' AND action = 'soumettre'")
    vides = (
        "SELECT role_id FROM roles_avant_soumettre r "
        "WHERE NOT EXISTS (SELECT 1 FROM permission_role p WHERE p.role_id = r.role_id)"
    )
    op.execute(
        "INSERT INTO permission (collaborateur_id, module, action) "
        f"SELECT id, 'tableau_de_bord', 'consulter' FROM collaborateur WHERE NOT sur_mesure AND role_id IN ({vides}) "
        "ON CONFLICT DO NOTHING"
    )
    op.execute(
        "INSERT INTO permission_role (role_id, module, action) "
        f"SELECT role_id, 'tableau_de_bord', 'consulter' FROM ({vides}) v"
    )
    # Toutes les migrations passent dans une même transaction : la table ne doit pas gêner une suivante.
    op.execute("DROP TABLE roles_avant_soumettre")


def downgrade() -> None:
    _etats(ETATS_AVANT)
