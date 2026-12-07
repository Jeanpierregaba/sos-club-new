"""championnat genie imhotep

Spec 068 (ADR-0020) : les éditions du Championnat national Génie Imhotep à partir de la 2e, les inscriptions des clubs
(fiche officielle), les rencontres, les qualifiés sans rencontre et les joueurs primés. La ligne de barème du club
champion (+200) est mise en service. La 2e édition (2026-2027) est créée avec son coup d'envoi, inscriptions à planifier
par l'équipe, pour que son compte à rebours reste en ligne. Uniquement des créations.

Revision ID: 52e45323c303
Revises: d7e4b1a90c36
Create Date: 2026-12-07

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "52e45323c303"
down_revision: str | Sequence[str] | None = "d7e4b1a90c36"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHAMPION = "club.champion_genie_imhotep"


def upgrade() -> None:
    op.create_table(
        "genie_edition",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("numero", sa.SmallInteger(), nullable=False),
        sa.Column("annee_scolaire", sa.String(length=9), nullable=False),
        sa.Column("inscriptions_du", sa.Date(), nullable=True),
        sa.Column("inscriptions_au", sa.Date(), nullable=True),
        sa.Column("coup_envoi", sa.DateTime(timezone=True), nullable=True),
        sa.Column("close_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("close_par", sa.Uuid(), nullable=True),
        sa.Column("champion_club_id", sa.Uuid(), nullable=True),
        sa.Column("cree_par", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("modifie_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(inscriptions_du IS NULL) = (inscriptions_au IS NULL)", name=op.f("ck_genie_edition_dates_ensemble")
        ),
        sa.CheckConstraint("inscriptions_du <= inscriptions_au", name=op.f("ck_genie_edition_dates_dans_l_ordre")),
        sa.CheckConstraint("numero >= 2", name=op.f("ck_genie_edition_numero_apres_la_premiere")),
        sa.ForeignKeyConstraint(
            ["champion_club_id"], ["club.id"], name=op.f("fk_genie_edition_champion_club_id_club"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["close_par"], ["utilisateur.id"], name=op.f("fk_genie_edition_close_par_utilisateur"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["cree_par"], ["utilisateur.id"], name=op.f("fk_genie_edition_cree_par_utilisateur"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_genie_edition")),
        sa.UniqueConstraint("annee_scolaire", name=op.f("uq_genie_edition_annee_scolaire")),
        sa.UniqueConstraint("numero", name=op.f("uq_genie_edition_numero")),
    )
    op.create_table(
        "genie_inscription",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("club_id", sa.Uuid(), nullable=False),
        sa.Column(
            "etat",
            sa.Enum(
                "brouillon",
                "envoyee",
                "validee",
                "a_corriger",
                name="etat_genie_inscription",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("commune", sa.String(length=100), nullable=True),
        sa.Column("chef_nom", sa.String(length=100), nullable=True),
        sa.Column("chef_prenom", sa.String(length=100), nullable=True),
        sa.Column("chef_telephone", sa.String(length=30), nullable=True),
        sa.Column("chef_email", sa.String(length=254), nullable=True),
        sa.Column("attestee_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("envoyee_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("envoyee_par", sa.Uuid(), nullable=True),
        sa.Column("decide_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decide_par", sa.Uuid(), nullable=True),
        sa.Column("motif", sa.String(length=500), nullable=True),
        sa.Column("cree_par", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("modifie_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(etat = 'a_corriger') = (motif IS NOT NULL)", name=op.f("ck_genie_inscription_motif_si_a_corriger")
        ),
        sa.CheckConstraint(
            "etat = 'brouillon' OR envoyee_le IS NOT NULL", name=op.f("ck_genie_inscription_envoi_date")
        ),
        sa.ForeignKeyConstraint(
            ["club_id"], ["club.id"], name=op.f("fk_genie_inscription_club_id_club"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["cree_par"],
            ["utilisateur.id"],
            name=op.f("fk_genie_inscription_cree_par_utilisateur"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["decide_par"],
            ["utilisateur.id"],
            name=op.f("fk_genie_inscription_decide_par_utilisateur"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["edition_id"],
            ["genie_edition.id"],
            name=op.f("fk_genie_inscription_edition_id_genie_edition"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["envoyee_par"],
            ["utilisateur.id"],
            name=op.f("fk_genie_inscription_envoyee_par_utilisateur"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_genie_inscription")),
        sa.UniqueConstraint("edition_id", "club_id", name="uq_genie_inscription_club"),
    )
    op.create_index(op.f("ix_genie_inscription_club_id"), "genie_inscription", ["club_id"], unique=False)
    op.create_index("ix_genie_inscription_edition_etat", "genie_inscription", ["edition_id", "etat"], unique=False)
    op.create_table(
        "genie_prime",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("eleve_id", sa.Uuid(), nullable=False),
        sa.Column("distinction", sa.String(length=120), nullable=False),
        sa.Column("rang", sa.SmallInteger(), nullable=False),
        sa.Column("par", sa.Uuid(), nullable=True),
        sa.Column("le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("rang >= 1", name=op.f("ck_genie_prime_rang_positif")),
        sa.ForeignKeyConstraint(
            ["edition_id"],
            ["genie_edition.id"],
            name=op.f("fk_genie_prime_edition_id_genie_edition"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["eleve_id"], ["utilisateur.id"], name=op.f("fk_genie_prime_eleve_id_utilisateur"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["par"], ["utilisateur.id"], name=op.f("fk_genie_prime_par_utilisateur"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_genie_prime")),
        sa.UniqueConstraint("edition_id", "eleve_id", "distinction", name="uq_genie_prime"),
    )
    op.create_table(
        "genie_qualification",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column(
            "etape",
            sa.Enum(
                "prefectorale",
                "communale",
                "inspectorale",
                "regionale",
                "quart",
                "demi",
                "finale",
                name="etape_genie_qualification",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("club_id", sa.Uuid(), nullable=False),
        sa.Column("dre_code", sa.String(length=30), nullable=True),
        sa.Column("motif", sa.String(length=300), nullable=False),
        sa.Column("par", sa.Uuid(), nullable=True),
        sa.Column("le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["club_id"], ["club.id"], name=op.f("fk_genie_qualification_club_id_club"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["dre_code"], ["dre.code"], name=op.f("fk_genie_qualification_dre_code_dre"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["edition_id"],
            ["genie_edition.id"],
            name=op.f("fk_genie_qualification_edition_id_genie_edition"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["par"], ["utilisateur.id"], name=op.f("fk_genie_qualification_par_utilisateur"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_genie_qualification")),
        sa.UniqueConstraint("edition_id", "etape", "club_id", name="uq_genie_qualification"),
    )
    op.create_table(
        "genie_rencontre",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column(
            "etape",
            sa.Enum(
                "prefectorale",
                "communale",
                "inspectorale",
                "regionale",
                "quart",
                "demi",
                "finale",
                name="etape_genie",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("groupe", sa.String(length=80), nullable=True),
        sa.Column("dre_code", sa.String(length=30), nullable=True),
        sa.Column("joue_le", sa.Date(), nullable=True),
        sa.Column("club_a_id", sa.Uuid(), nullable=False),
        sa.Column("club_b_id", sa.Uuid(), nullable=False),
        sa.Column("points_a", sa.SmallInteger(), nullable=False),
        sa.Column("points_b", sa.SmallInteger(), nullable=False),
        sa.Column("gagnant_id", sa.Uuid(), nullable=False),
        sa.Column("saisie_par", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("modifie_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(etape IN ('quart', 'demi', 'finale')) = (dre_code IS NULL)",
            name=op.f("ck_genie_rencontre_dre_hors_nationale"),
        ),
        sa.CheckConstraint("club_a_id <> club_b_id", name=op.f("ck_genie_rencontre_deux_clubs")),
        sa.CheckConstraint("gagnant_id IN (club_a_id, club_b_id)", name=op.f("ck_genie_rencontre_gagnant_parmi_eux")),
        sa.CheckConstraint("points_a >= 0 AND points_b >= 0", name=op.f("ck_genie_rencontre_points_positifs")),
        sa.ForeignKeyConstraint(
            ["club_a_id"], ["club.id"], name=op.f("fk_genie_rencontre_club_a_id_club"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["club_b_id"], ["club.id"], name=op.f("fk_genie_rencontre_club_b_id_club"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["dre_code"], ["dre.code"], name=op.f("fk_genie_rencontre_dre_code_dre"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["edition_id"],
            ["genie_edition.id"],
            name=op.f("fk_genie_rencontre_edition_id_genie_edition"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["gagnant_id"], ["club.id"], name=op.f("fk_genie_rencontre_gagnant_id_club"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["saisie_par"],
            ["utilisateur.id"],
            name=op.f("fk_genie_rencontre_saisie_par_utilisateur"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_genie_rencontre")),
    )
    op.create_index("ix_genie_rencontre_edition_etape", "genie_rencontre", ["edition_id", "etape"], unique=False)
    op.create_table(
        "genie_encadrant",
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("encadreur_id", sa.Uuid(), nullable=False),
        sa.Column("rang", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint("rang BETWEEN 1 AND 3", name=op.f("ck_genie_encadrant_rang_de_1_a_3")),
        sa.ForeignKeyConstraint(
            ["encadreur_id"],
            ["utilisateur.id"],
            name=op.f("fk_genie_encadrant_encadreur_id_utilisateur"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["genie_inscription.id"],
            name=op.f("fk_genie_encadrant_inscription_id_genie_inscription"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("inscription_id", "encadreur_id", name=op.f("pk_genie_encadrant")),
    )
    op.create_table(
        "genie_participant",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("eleve_id", sa.Uuid(), nullable=False),
        sa.Column(
            "bloc",
            sa.Enum("titulaire", "remplacant", name="bloc_genie", native_enum=False, create_constraint=True, length=20),
            nullable=False,
        ),
        sa.Column("rang", sa.SmallInteger(), nullable=False),
        sa.Column("contact", sa.String(length=30), nullable=True),
        sa.CheckConstraint("rang BETWEEN 1 AND 6", name=op.f("ck_genie_participant_rang_de_1_a_6")),
        sa.ForeignKeyConstraint(
            ["edition_id"],
            ["genie_edition.id"],
            name=op.f("fk_genie_participant_edition_id_genie_edition"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["eleve_id"],
            ["utilisateur.id"],
            name=op.f("fk_genie_participant_eleve_id_utilisateur"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["genie_inscription.id"],
            name=op.f("fk_genie_participant_inscription_id_genie_inscription"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_genie_participant")),
        sa.UniqueConstraint("edition_id", "eleve_id", name="uq_genie_participant_eleve"),
        sa.UniqueConstraint("inscription_id", "bloc", "rang", name="uq_genie_participant_place"),
    )
    op.create_index(op.f("ix_genie_participant_eleve_id"), "genie_participant", ["eleve_id"], unique=False)
    op.execute(
        sa.text(
            "INSERT INTO bareme (code, beneficiaire, libelle, montant, propose, en_service, actif, ordre) "
            "SELECT :code, 'club', 'Champion national Génie Imhotep', 200, false, true, true, "
            "coalesce(max(ordre), 0) + 1 FROM bareme "
            "ON CONFLICT (code) DO UPDATE SET en_service = true"
        ).bindparams(code=CHAMPION)
    )
    op.execute(
        "INSERT INTO genie_edition (id, numero, annee_scolaire, coup_envoi) "
        "VALUES (gen_random_uuid(), 2, '2026-2027', '2027-03-01T00:00:00+00:00')"
    )


def downgrade() -> None:
    connexion = op.get_bind()
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("LOCK TABLE genie_inscription IN ACCESS EXCLUSIVE MODE")
    if connexion.scalar(sa.text("SELECT count(*) FROM genie_inscription")):
        raise RuntimeError("Des clubs sont inscrits au championnat : la migration ne les efface pas.")
    if connexion.scalar(
        sa.text("SELECT count(*) FROM mouvement_points WHERE action = :code").bindparams(code=CHAMPION)
    ):
        raise RuntimeError("Des points de champion ont été versés : la migration ne les efface pas.")
    op.execute(sa.text("DELETE FROM bareme WHERE code = :code").bindparams(code=CHAMPION))
    op.drop_index(op.f("ix_genie_participant_eleve_id"), table_name="genie_participant")
    op.drop_table("genie_participant")
    op.drop_table("genie_encadrant")
    op.drop_index("ix_genie_rencontre_edition_etape", table_name="genie_rencontre")
    op.drop_table("genie_rencontre")
    op.drop_table("genie_qualification")
    op.drop_table("genie_prime")
    op.drop_index("ix_genie_inscription_edition_etat", table_name="genie_inscription")
    op.drop_index(op.f("ix_genie_inscription_club_id"), table_name="genie_inscription")
    op.drop_table("genie_inscription")
    op.drop_table("genie_edition")
