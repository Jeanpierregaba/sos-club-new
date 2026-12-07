"""Ce que voit le public du championnat (spec 068, ADR-0020) : éditions, clubs validés, rencontres, champion, primés.

Schémas dédiés, sans aucun identifiant : ni de compte, ni de club. Aucun nom, prénom ni contact d'élève, d'encadrant ou
de chef d'établissement. Un joueur primé paraît par son pseudonyme ; s'il s'est opposé aux classements publics, ou si
son compte n'est plus actif (effacement demandé ou fait, spec 063), il paraît « Un élève de <établissement> », sans
son club. Le motif d'un qualifié sans rencontre, écrit librement par l'équipe, reste dans l'admin.
"""

import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clubs.models import Club
from app.comptes.inscription import Refus
from app.comptes.models import StatutCompte, Utilisateur
from app.eleves.models import Eleve
from app.genie_imhotep import editions
from app.genie_imhotep.models import Edition, EtatInscriptionGenie, Inscription, Participant, Prime
from app.genie_imhotep.resultats import ORDRE, etat_resultats, infos_clubs, ordre_rencontre
from app.genie_imhotep.schemas import (
    ClubGeniePublic,
    ClubRencontreGenie,
    EditionGeniePublic,
    EditionGenieResumePublic,
    EditionsGeniePublic,
    PrimeGeniePublic,
    QualificationGeniePublic,
    RencontreGeniePublic,
)
from app.referentiel.models import Etablissement

_ANNEE = re.compile(r"^\d{4}-\d{4}$")


def _public(club: ClubRencontreGenie) -> ClubGeniePublic:
    return ClubGeniePublic(nom=club.nom, etablissement=club.etablissement, dre=club.dre)


async def _champion(db: AsyncSession, edition: Edition) -> ClubGeniePublic | None:
    if edition.champion_club_id is None:
        return None
    clubs = await infos_clubs(db, (edition.champion_club_id,))
    return _public(clubs[edition.champion_club_id][0]) if clubs else None


async def liste(db: AsyncSession) -> EditionsGeniePublic:
    toutes = (await db.scalars(select(Edition).order_by(Edition.numero.desc()))).all()
    return EditionsGeniePublic(
        editions=[
            EditionGenieResumePublic(
                numero=e.numero,
                annee_scolaire=e.annee_scolaire,
                coup_envoi=e.coup_envoi,
                close=e.close_le is not None,
                champion=await _champion(db, e),
            )
            for e in toutes
        ]
    )


async def _primes(db: AsyncSession, edition_id: UUID) -> list[PrimeGeniePublic]:
    masque = (Utilisateur.masquer_des_classements.is_(True)) | (Utilisateur.statut != StatutCompte.actif)
    lignes = await db.execute(
        select(Prime.distinction, Prime.rang, Eleve.pseudonyme, masque, Club.nom, Etablissement.nom)
        .join(Utilisateur, Utilisateur.id == Prime.eleve_id)
        .join(Eleve, Eleve.utilisateur_id == Utilisateur.id)
        .join(Participant, (Participant.eleve_id == Prime.eleve_id) & (Participant.edition_id == Prime.edition_id))
        .join(Inscription, Inscription.id == Participant.inscription_id)
        .join(Club, Club.id == Inscription.club_id)
        .join(Etablissement, Etablissement.id == Club.etablissement_id)
        .where(Prime.edition_id == edition_id, Inscription.etat == EtatInscriptionGenie.validee)
        .order_by(Prime.rang, Prime.le)
    )
    return [
        PrimeGeniePublic(
            joueur=None if cache else pseudonyme,
            etablissement=etablissement,
            club=None if cache else club,
            distinction=distinction,
            rang=rang,
        )
        for distinction, rang, pseudonyme, cache, club, etablissement in lignes
    ]


async def detail(db: AsyncSession, annee_scolaire: str) -> EditionGeniePublic:
    edition = (
        await db.scalar(select(Edition).where(Edition.annee_scolaire == annee_scolaire))
        if _ANNEE.match(annee_scolaire)
        else None
    )
    if edition is None:
        raise Refus(editions.INTROUVABLE, 404)
    etat = await etat_resultats(db, edition.id)
    clubs = await infos_clubs(
        db,
        etat.valides
        | {c for r in etat.rencontres for c in (r.club_a_id, r.club_b_id)}
        | {q.club_id for q in etat.qualifications},
    )

    def club(id_: UUID) -> ClubGeniePublic:
        return _public(clubs[id_][0])

    return EditionGeniePublic(
        numero=edition.numero,
        annee_scolaire=edition.annee_scolaire,
        coup_envoi=edition.coup_envoi,
        inscriptions_du=edition.inscriptions_du,
        inscriptions_au=edition.inscriptions_au,
        close=edition.close_le is not None,
        champion=club(edition.champion_club_id) if edition.champion_club_id in clubs else None,
        clubs=sorted((club(c) for c in etat.valides if c in clubs), key=lambda c: (c.dre, c.nom)),
        rencontres=[
            RencontreGeniePublic(
                etape=r.etape,
                groupe=r.groupe,
                joue_le=r.joue_le,
                club_a=club(r.club_a_id),
                club_b=club(r.club_b_id),
                points_a=r.points_a,
                points_b=r.points_b,
                gagnant="a" if r.gagnant_id == r.club_a_id else "b",
            )
            for r in sorted(etat.rencontres, key=ordre_rencontre)
        ],
        qualifications=[
            QualificationGeniePublic(etape=q.etape, club=club(q.club_id))
            for q in sorted(etat.qualifications, key=lambda q: (ORDRE[q.etape], q.le))
        ],
        primes=await _primes(db, edition.id),
    )
