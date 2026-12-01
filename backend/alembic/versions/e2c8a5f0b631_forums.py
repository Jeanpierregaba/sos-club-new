"""forums (spec 058, ADR-0017)

Quatre tables, et les contraintes du moteur de modération élargies aux forums publics et à leurs messages. Non
destructive ; l'action « Sujet de forum validé » entre en service.

Revision ID: e2c8a5f0b631
Revises: b7d30f5ac914
Create Date: 2026-12-01

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e2c8a5f0b631"
down_revision: str | Sequence[str] | None = "b7d30f5ac914"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RAPPORTS = "'rapport_activite', 'rapport_mensuel', 'bilan_semestriel'"
DU_CLUB = f"'fiche_club', 'evenement', {RAPPORTS}"


def _contraintes(sans_adresse: str, avec_parent: str) -> None:
    for nom, condition in (
        (
            "adresse_si_publie",
            f"version_publiee_id IS NULL OR adresse IS NOT NULL OR parent_id IS NOT NULL OR type IN ({sans_adresse})",
        ),
        ("contenu_du_club", f"(type IN ('actualite', {sans_adresse})) = (club_id IS NOT NULL)"),
        ("contenu_a_un_parent", f"(type IN ({avec_parent})) = (parent_id IS NOT NULL)"),
    ):
        op.drop_constraint(op.f(f"ck_contenu_{nom}"), "contenu", type_="check")
        op.create_check_constraint(op.f(f"ck_contenu_{nom}"), "contenu", condition)


def upgrade() -> None:
    # L'API sert pendant la migration : au-delà de 10 secondes d'attente, rien n'est écrit et on relance.
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.create_table(
        "forum",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("club_id", sa.Uuid(), nullable=False),
        sa.Column("cree_par", sa.Uuid(), nullable=True),
        sa.Column(
            "visibilite",
            sa.Enum("prive", "public", name="visibilite_forum", native_enum=False, create_constraint=True, length=20),
            nullable=False,
        ),
        sa.Column(
            "etat",
            sa.Enum(
                "ouvert", "clos", "retire", name="etat_forum", native_enum=False, create_constraint=True, length=20
            ),
            nullable=False,
        ),
        sa.Column("contenu_id", sa.Uuid(), nullable=True),
        sa.Column("titre", sa.String(length=120), nullable=True),
        sa.Column("axe_code", sa.String(length=40), nullable=True),
        sa.Column("presentation", sa.Text(), nullable=True),
        sa.Column("motif", sa.String(length=500), nullable=True),
        sa.Column("dernier_message_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("modifie_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(visibilite = 'public' AND contenu_id IS NOT NULL AND titre IS NULL AND presentation IS NULL AND axe_code IS NULL) OR (visibilite = 'prive' AND contenu_id IS NULL AND titre IS NOT NULL AND presentation IS NOT NULL AND axe_code IS NOT NULL)",
            name=op.f("ck_forum_sujet_selon_visibilite"),
        ),
        sa.ForeignKeyConstraint(["axe_code"], ["axe.code"], name=op.f("fk_forum_axe_code_axe"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["club_id"], ["club.id"], name=op.f("fk_forum_club_id_club"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["contenu_id"], ["contenu.id"], name=op.f("fk_forum_contenu_id_contenu"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["cree_par"], ["utilisateur.id"], name=op.f("fk_forum_cree_par_utilisateur"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forum")),
        sa.UniqueConstraint("contenu_id", name=op.f("uq_forum_contenu_id")),
    )
    op.create_index("ix_forum_club_id_etat", "forum", ["club_id", "etat"], unique=False)
    op.create_table(
        "forum_exclusion",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("forum_id", sa.Uuid(), nullable=False),
        sa.Column("eleve_id", sa.Uuid(), nullable=False),
        sa.Column("par", sa.Uuid(), nullable=True),
        sa.Column("motif", sa.String(length=500), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("levee_le", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["eleve_id"], ["utilisateur.id"], name=op.f("fk_forum_exclusion_eleve_id_utilisateur"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["forum_id"], ["forum.id"], name=op.f("fk_forum_exclusion_forum_id_forum"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["par"], ["utilisateur.id"], name=op.f("fk_forum_exclusion_par_utilisateur"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forum_exclusion")),
    )
    op.create_index(
        "uq_forum_exclusion_en_cours",
        "forum_exclusion",
        ["forum_id", "eleve_id"],
        unique=True,
        postgresql_where=sa.text("levee_le IS NULL"),
    )
    op.create_table(
        "forum_message",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("forum_id", sa.Uuid(), nullable=False),
        sa.Column("auteur_id", sa.Uuid(), nullable=True),
        sa.Column("texte", sa.Text(), nullable=False),
        sa.Column("reponse_a", sa.Uuid(), nullable=True),
        sa.Column(
            "etat",
            sa.Enum(
                "visible",
                "masque",
                "retire",
                name="etat_message_forum",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("retabli_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retire_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retire_par", sa.Uuid(), nullable=True),
        sa.Column("motif", sa.String(length=500), nullable=True),
        sa.Column("cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("etat <> 'retire' OR retire_le IS NOT NULL", name=op.f("ck_forum_message_retrait_date")),
        sa.ForeignKeyConstraint(
            ["auteur_id"], ["utilisateur.id"], name=op.f("fk_forum_message_auteur_id_utilisateur"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["forum_id"], ["forum.id"], name=op.f("fk_forum_message_forum_id_forum"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reponse_a"],
            ["forum_message.id"],
            name=op.f("fk_forum_message_reponse_a_forum_message"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["retire_par"],
            ["utilisateur.id"],
            name=op.f("fk_forum_message_retire_par_utilisateur"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forum_message")),
    )
    op.create_index("ix_forum_message_auteur_id_cree_le", "forum_message", ["auteur_id", "cree_le"], unique=False)
    op.create_index("ix_forum_message_forum_id_id", "forum_message", ["forum_id", "id"], unique=False)
    op.create_table(
        "forum_signalement",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("forum_id", sa.Uuid(), nullable=False),
        sa.Column("message_id", sa.Uuid(), nullable=True),
        sa.Column("contenu_id", sa.Uuid(), nullable=True),
        sa.Column("par", sa.Uuid(), nullable=True),
        sa.Column("motif", sa.String(length=500), nullable=False),
        sa.Column(
            "etat",
            sa.Enum(
                "en_attente",
                "rejete",
                "confirme",
                name="etat_signalement_forum",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("decide_par", sa.Uuid(), nullable=True),
        sa.Column("decide_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "etat = 'en_attente' OR decide_le IS NOT NULL", name=op.f("ck_forum_signalement_decision_datee")
        ),
        sa.CheckConstraint("(message_id IS NULL) <> (contenu_id IS NULL)", name=op.f("ck_forum_signalement_une_cible")),
        sa.ForeignKeyConstraint(
            ["contenu_id"], ["contenu.id"], name=op.f("fk_forum_signalement_contenu_id_contenu"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["decide_par"],
            ["utilisateur.id"],
            name=op.f("fk_forum_signalement_decide_par_utilisateur"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["forum_id"], ["forum.id"], name=op.f("fk_forum_signalement_forum_id_forum"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["message_id"],
            ["forum_message.id"],
            name=op.f("fk_forum_signalement_message_id_forum_message"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["par"], ["utilisateur.id"], name=op.f("fk_forum_signalement_par_utilisateur"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forum_signalement")),
    )
    op.create_index("ix_forum_signalement_forum_id_etat", "forum_signalement", ["forum_id", "etat"], unique=False)
    op.create_index("ix_forum_signalement_par_cree_le", "forum_signalement", ["par", "cree_le"], unique=False)
    op.create_index(
        "uq_forum_signalement_contenu",
        "forum_signalement",
        ["contenu_id", "par"],
        unique=True,
        postgresql_where=sa.text("contenu_id IS NOT NULL"),
    )
    op.create_index(
        "uq_forum_signalement_message",
        "forum_signalement",
        ["message_id", "par"],
        unique=True,
        postgresql_where=sa.text("message_id IS NOT NULL"),
    )
    _contraintes(f"'forum', {DU_CLUB}", "'commentaire', 'partage', 'message_forum'")
    op.execute("UPDATE bareme SET en_service = true WHERE code = 'encadreur.sujet_forum'")


def downgrade() -> None:
    connexion = op.get_bind()
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("LOCK TABLE forum IN ACCESS EXCLUSIVE MODE")
    if connexion.scalar(sa.text("SELECT count(*) FROM forum")):
        raise RuntimeError("Des forums existent : la migration ne les efface pas.")
    op.execute("UPDATE bareme SET en_service = false WHERE code = 'encadreur.sujet_forum'")
    _contraintes(DU_CLUB, "'commentaire', 'partage'")
    op.drop_index(
        "uq_forum_signalement_message",
        table_name="forum_signalement",
        postgresql_where=sa.text("message_id IS NOT NULL"),
    )
    op.drop_index(
        "uq_forum_signalement_contenu",
        table_name="forum_signalement",
        postgresql_where=sa.text("contenu_id IS NOT NULL"),
    )
    op.drop_index("ix_forum_signalement_par_cree_le", table_name="forum_signalement")
    op.drop_index("ix_forum_signalement_forum_id_etat", table_name="forum_signalement")
    op.drop_table("forum_signalement")
    op.drop_index("ix_forum_message_forum_id_id", table_name="forum_message")
    op.drop_index("ix_forum_message_auteur_id_cree_le", table_name="forum_message")
    op.drop_table("forum_message")
    op.drop_index(
        "uq_forum_exclusion_en_cours", table_name="forum_exclusion", postgresql_where=sa.text("levee_le IS NULL")
    )
    op.drop_table("forum_exclusion")
    op.drop_index("ix_forum_club_id_etat", table_name="forum")
    op.drop_table("forum")
