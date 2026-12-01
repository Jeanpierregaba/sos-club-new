"""descriptions de quiz sans numéro de spec

Les quiz de la banque officielle (specs 049 et 050) montraient aux joueurs « (spec 049) » ou « (spec 050) ». Ce repère
interne sert aux migrations c5f1a8e3d920 et d7b3e9f14a62 pour reconnaître leurs quiz : les données gelées le gardent, et
le retour arrière le remet en place. Une description dont l'équipe a réécrit le début n'est pas touchée.

Revision ID: a94e61c7d025
Revises: c17a5e90d3b8
Create Date: 2026-12-01

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a94e61c7d025"
down_revision: str | Sequence[str] | None = "c17a5e90d3b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (texte montré aux joueurs, repère interne). Le séparateur « · » évite de confondre les deux banques.
BANQUES = (
    ("Banque officielle des Clubs Santé", " (spec 049)"),
    ("Banque officielle des Clubs Santé, 100 quiz", " (spec 050)"),
)
SEPARATEUR = " · "


def _remplacer(avant: str, apres: str) -> None:
    # `modifie_le` ne change pas : ce n'est pas une modification de l'équipe, et la liste de l'admin se trie dessus.
    # Au retour arrière, le repère allonge le texte : `left` évite de dépasser la colonne.
    op.execute(
        sa.text(
            "UPDATE quiz SET description = left(:apres || substr(description, char_length(:avant) + 1), 300), "
            "version = version + 1 WHERE starts_with(description, :avant)"
        ).bindparams(sa.bindparam("avant", avant, type_=sa.Text()), sa.bindparam("apres", apres, type_=sa.Text()))
    )


def upgrade() -> None:
    for texte, repere in BANQUES:
        _remplacer(f"{texte}{repere}{SEPARATEUR}", f"{texte}{SEPARATEUR}")


def downgrade() -> None:
    for texte, repere in BANQUES:
        _remplacer(f"{texte}{SEPARATEUR}", f"{texte}{repere}{SEPARATEUR}")
