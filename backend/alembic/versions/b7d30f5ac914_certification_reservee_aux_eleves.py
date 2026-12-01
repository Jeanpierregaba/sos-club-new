"""certification réservée aux élèves (spec 057)

Les certificats valides d'encadreurs sont révoqués, leurs points retirés par une ligne opposée (dans le semestre et
l'année du gain, comme `registre.annuler_ligne`), et les titulaires prévenus. Leurs parties de certification en cours
sont closes : elles réserveraient une vie. Leurs badges et leurs places restent en base, sans s'afficher.

Revision ID: b7d30f5ac914
Revises: a94e61c7d025
Create Date: 2026-12-01

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7d30f5ac914"
down_revision: str | Sequence[str] | None = "a94e61c7d025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MOTIF = "La certification Génie Imhotep est désormais réservée aux élèves."
ENCADREURS = "SELECT id FROM utilisateur WHERE role = 'encadreur'"


# Les encadreurs que la migration va débiter ou prévenir, ou dont elle clôt une partie.
CONCERNES = """
    SELECT id FROM utilisateur WHERE role = 'encadreur' AND (
        EXISTS (SELECT 1 FROM certificat c WHERE c.utilisateur_id = utilisateur.id AND c.etat = 'valide')
        OR EXISTS (SELECT 1 FROM tentative_quiz t WHERE t.joueur_id = utilisateur.id AND t.etat = 'en_cours'))
    ORDER BY id FOR NO KEY UPDATE
"""


def upgrade() -> None:
    # L'API sert pendant la migration. Les comptes d'abord, comme elle (partie, décision de modération), puis les tables
    # en mode EXCLUSIVE, qui attend aussi les lignes déjà verrouillées. Au-delà de 10 secondes d'attente, la migration
    # échoue sans rien écrire : on la relance.
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(CONCERNES)
    op.execute("LOCK TABLE tentative_quiz, place_reussie, mouvement_points, badge_obtenu, certificat IN EXCLUSIVE MODE")
    op.execute(
        "UPDATE bareme SET actif = false, en_service = false, propose = false, version = version + 1, "
        "modifie_le = now() WHERE code = 'encadreur.certification'"
    )
    op.execute(
        f"""
        UPDATE tentative_quiz SET etat = 'terminee', reussie = false, terminee_le = greatest(now(), commencee_le)
        WHERE etat = 'en_cours' AND NOT essai AND joueur_id IN ({ENCADREURS})
          AND quiz_id IN (SELECT id FROM quiz WHERE parcours = 'certification')
        """
    )
    # Le retrait d'abord : il se fonde sur les certificats encore valides. Un gain déjà annulé ne l'est pas deux fois.
    motif = sa.bindparam("motif", MOTIF, type_=sa.Text())
    op.execute(
        sa.text(
            f"""
            INSERT INTO mouvement_points (id, utilisateur_id, action, montant, annee_id, semestre_id, cle, annule_id,
                                          motif, club_id, demi_points_club)
            SELECT uuidv7(), m.utilisateur_id, m.action, -m.montant, m.annee_id, m.semestre_id,
                   'annulation:' || m.id, m.id, :motif, m.club_id, -m.demi_points_club
            FROM certificat c JOIN mouvement_points m ON m.id = c.mouvement_id
            WHERE c.etat = 'valide' AND c.utilisateur_id IN ({ENCADREURS})
              AND NOT EXISTS (SELECT 1 FROM mouvement_points a WHERE a.annule_id = m.id)
            """
        ).bindparams(motif)
    )
    op.execute(
        sa.text(
            f"""
            INSERT INTO notification (id, utilisateur_id, type, titre, message, lien)
            SELECT uuidv7(), utilisateur_id, 'certification_revocation', 'Ton certificat Génie Imhotep est révoqué',
                   :motif, '/certification/parcours'
            FROM certificat WHERE etat = 'valide' AND utilisateur_id IN ({ENCADREURS})
            """
        ).bindparams(motif)
    )
    op.execute(
        sa.text(
            f"""
            UPDATE certificat SET etat = 'revoque', motif = :motif, decide_le = now()
            WHERE etat = 'valide' AND utilisateur_id IN ({ENCADREURS})
            """
        ).bindparams(motif)
    )
    if not op.get_context().as_sql:
        revoques, retires = (
            op.get_bind()
            .execute(
                sa.text(
                    f"SELECT (SELECT count(*) FROM certificat WHERE motif = :motif), (SELECT coalesce(sum(-montant), 0) "
                    f"FROM mouvement_points WHERE motif = :motif AND utilisateur_id IN ({ENCADREURS}))"
                ).bindparams(motif)
            )
            .one()
        )
        print(f"Spec 057 : {revoques} certificat(s) d'encadreurs révoqué(s), {retires} points retirés.")


def downgrade() -> None:
    op.execute(
        "UPDATE bareme SET actif = true, en_service = true, propose = true, version = version + 1, modifie_le = now() "
        "WHERE code = 'encadreur.certification'"
    )
    print(
        "Spec 057 : la ligne du barème est rouverte. Les certificats révoqués et les points retirés ne se défont pas."
    )
