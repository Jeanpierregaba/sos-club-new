"""Résultats du championnat (spec 068) : rencontres, qualifiés sans rencontre, champion et ses points, primés, clôture.

La qualification ne se stocke pas : un club joue une étape s'il a gagné sa rencontre de l'étape précédente, ou s'il y
est qualifié sans rencontre ; la première étape demande seulement une inscription validée. Toute écriture verrouille
l'édition : les règles se vérifient une requête à la fois, et les points du champion ne partent jamais deux fois.

Les 4 premières phases se saisissent par la DRE des deux clubs (ou le national) ; la phase nationale, les primés et la
clôture par l'équipe nationale. Le journal ne garde que des identifiants, des étapes et des scores.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Select, delete, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.clubs.models import Club
from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.eleves.models import Eleve
from app.genie_imhotep import editions
from app.genie_imhotep.models import (
    ETAPES,
    NATIONALES,
    Edition,
    Etape,
    EtatInscriptionGenie,
    Inscription,
    Participant,
    Prime,
    Qualification,
    Rencontre,
)
from app.genie_imhotep.schemas import (
    CandidatPrimeGenie,
    ClotureGenieEntree,
    ClubRencontreGenie,
    ClubResultatGenie,
    EditionGenieAdmin,
    PrimeGenieAdmin,
    PrimeGenieEntree,
    PrimesGenieAdmin,
    QualificationGenieAdmin,
    QualificationGenieEntree,
    RencontreGenieAdmin,
    RencontreGenieEntree,
    RencontreGenieModification,
    ResultatsGenieAdmin,
)
from app.points import service as points
from app.points.bareme import CHAMPION_GENIE
from app.points.models import MouvementPoints
from app.referentiel.models import Dre, Etablissement, Iesg
from app.validations.models import CauseDemande

ORDRE = {etape: rang for rang, etape in enumerate(ETAPES)}
MAX_PAR_ETAPE = {Etape.quart: 4, Etape.demi: 2, Etape.finale: 1}
MESSAGES_MAX = {
    Etape.quart: "La phase nationale compte 4 quarts de finale.",
    Etape.demi: "La phase nationale compte 2 demi-finales.",
    Etape.finale: "La phase nationale ne compte qu'une finale.",
}

NATIONALE = "La phase nationale se saisit par l'équipe nationale."
CLUB_INTROUVABLE = "Ce club n'existe pas."
RENCONTRE_INTROUVABLE = "Cette rencontre n'existe pas."
QUALIFICATION_INTROUVABLE = "Cette qualification n'existe pas."
PRIME_INTROUVABLE = "Ce joueur primé n'existe pas."
RENCONTRE_CHANGEE = "La rencontre a changé : recharge la page."
NON_VALIDE = "Seul un club dont l'inscription est validée joue une rencontre."
MEME_DRE = "Avant la phase nationale, une rencontre oppose deux clubs de la même DRE."
NON_QUALIFIE = "Un des deux clubs n'est pas qualifié pour cette étape."
DEJA_JOUE = "Un des deux clubs a déjà sa rencontre à cette étape."
DEJA_PLUS_LOIN = "Un des deux clubs est déjà qualifié pour l'étape suivante."
EGALITE = "Égalité : désigne le club gagnant parmi les deux."
SUITE = "Le gagnant joue déjà l'étape suivante : retire d'abord ses résultats suivants."
AVANT_LE_JEU = "Les rencontres se saisissent après la clôture des inscriptions et le coup d'envoi."
SANS_CHAMPION = "L'édition n'a pas encore de champion : saisis d'abord la finale."


def precedente(etape: Etape) -> Etape | None:
    rang = ORDRE[etape]
    return ETAPES[rang - 1] if rang > 0 else None


def suivante(etape: Etape) -> Etape | None:
    rang = ORDRE[etape]
    return ETAPES[rang + 1] if rang + 1 < len(ETAPES) else None


@dataclass
class _Etat:
    """Les résultats d'une édition, lus une fois pour vérifier les règles de qualification."""

    valides: set[UUID]
    rencontres: list[Rencontre]
    qualifications: list[Qualification]

    def rencontre_de(self, club: UUID, etape: Etape | None) -> Rencontre | None:
        return next(
            (r for r in self.rencontres if r.etape == etape and club in (r.club_a_id, r.club_b_id)),
            None,
        )

    def qualifie_sans_rencontre(self, club: UUID, etape: Etape | None) -> bool:
        return any(q.club_id == club and q.etape == etape for q in self.qualifications)

    def qualifie(self, club: UUID, etape: Etape) -> bool:
        if club not in self.valides:
            return False
        avant = precedente(etape)
        if avant is None or self.qualifie_sans_rencontre(club, etape):
            return True
        rencontre = self.rencontre_de(club, avant)
        return rencontre is not None and rencontre.gagnant_id == club

    def plus_loin(self, club: UUID, etape: Etape) -> bool:
        """Le club a déjà une rencontre ou une qualification après cette étape."""
        rang = ORDRE[etape]
        return any(ORDRE[q.etape] > rang for q in self.qualifications if q.club_id == club) or any(
            ORDRE[r.etape] > rang for r in self.rencontres if club in (r.club_a_id, r.club_b_id)
        )

    def a_jouer(self, club: UUID) -> Etape | None:
        if club not in self.valides:
            return None
        for etape in ETAPES:
            rencontre = self.rencontre_de(club, etape)
            if rencontre is None:
                apres = suivante(etape)
                if apres is not None and self.qualifie_sans_rencontre(club, apres):
                    continue
                return etape
            if rencontre.gagnant_id != club:
                return None
        # Champion.
        return None


async def etat_resultats(db: AsyncSession, edition_id: UUID) -> _Etat:
    valides = set(
        (
            await db.scalars(
                select(Inscription.club_id).where(
                    Inscription.edition_id == edition_id, Inscription.etat == EtatInscriptionGenie.validee
                )
            )
        ).all()
    )
    rencontres = list((await db.scalars(select(Rencontre).where(Rencontre.edition_id == edition_id))).all())
    qualifications = list((await db.scalars(select(Qualification).where(Qualification.edition_id == edition_id))).all())
    return _Etat(valides, rencontres, qualifications)


async def infos_clubs(db: AsyncSession, ids: Iterable[UUID]) -> dict[UUID, tuple[ClubRencontreGenie, str]]:
    """Nom, établissement et DRE des clubs, avec le code de leur DRE."""
    voulus = set(ids)
    if not voulus:
        return {}
    lignes = await db.execute(
        select(Club.id, Club.nom, Etablissement.nom, Dre.nom, Iesg.dre_code)
        .join(Etablissement, Etablissement.id == Club.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .join(Dre, Dre.code == Iesg.dre_code)
        .where(Club.id.in_(voulus))
    )
    return {
        id_: (ClubRencontreGenie(id=id_, nom=nom, etablissement=etab, dre=dre), code)
        for id_, nom, etab, dre, code in lignes
    }


def _vue_rencontre(rencontre: Rencontre, clubs: dict[UUID, tuple[ClubRencontreGenie, str]]) -> RencontreGenieAdmin:
    return RencontreGenieAdmin(
        id=rencontre.id,
        etape=rencontre.etape,
        groupe=rencontre.groupe,
        dre_code=rencontre.dre_code,
        joue_le=rencontre.joue_le,
        club_a=clubs[rencontre.club_a_id][0],
        club_b=clubs[rencontre.club_b_id][0],
        points_a=rencontre.points_a,
        points_b=rencontre.points_b,
        gagnant_id=rencontre.gagnant_id,
        version=rencontre.version,
    )


def _vue_qualification(
    qualification: Qualification, clubs: dict[UUID, tuple[ClubRencontreGenie, str]]
) -> QualificationGenieAdmin:
    return QualificationGenieAdmin(
        id=qualification.id,
        etape=qualification.etape,
        club=clubs[qualification.club_id][0],
        motif=qualification.motif,
        le=qualification.le,
    )


def ordre_rencontre(rencontre: Rencontre) -> tuple[int, str, UUID]:
    return (ORDRE[rencontre.etape], rencontre.groupe or "", rencontre.id)


# Droits ------------------------------------------------------------------------------------------------------


def _national_si(acces: Acces, etape: Etape) -> None:
    if etape in NATIONALES and not acces.national:
        raise Refus(NATIONALE, 403)


def _dans_le_perimetre(acces: Acces, dre_code: str | None, message: str) -> None:
    if not acces.national and dre_code != acces.collaborateur.perimetre_dre:
        raise Refus(message, 404)


async def _ouverte_aux_resultats(db: AsyncSession, edition_id: UUID) -> Edition:
    edition = await editions.lire(db, edition_id, verrouiller=True)
    if edition.close_le is not None:
        raise Refus(editions.CLOSE, 409)
    return edition


async def _en_jeu(db: AsyncSession, edition_id: UUID) -> Edition:
    """Rencontres et qualifications : une fois les inscriptions closes et le coup d'envoi passé. Jusque-là, une
    fiche se corrige librement (un joueur parti se remplace) et la page publique annonce l'édition « à venir »."""
    edition = await _ouverte_aux_resultats(db, edition_id)
    if editions.ouverte(edition) or edition.coup_envoi is None or edition.coup_envoi > datetime.now(UTC):
        raise Refus(AVANT_LE_JEU, 409)
    return edition


# Lecture -----------------------------------------------------------------------------------------------------


async def resultats(db: AsyncSession, acces: Acces, edition_id: UUID) -> ResultatsGenieAdmin:
    await editions.lire(db, edition_id)
    etat = await etat_resultats(db, edition_id)
    clubs = await infos_clubs(
        db,
        etat.valides
        | {c for r in etat.rencontres for c in (r.club_a_id, r.club_b_id)}
        | {q.club_id for q in etat.qualifications},
    )
    perimetre = None if acces.national else acces.collaborateur.perimetre_dre

    def visible(code: str | None) -> bool:
        return perimetre is None or code == perimetre

    return ResultatsGenieAdmin(
        rencontres=[
            _vue_rencontre(r, clubs) for r in sorted(etat.rencontres, key=ordre_rencontre) if visible(r.dre_code)
        ],
        qualifications=[
            _vue_qualification(q, clubs)
            for q in sorted(etat.qualifications, key=lambda q: (ORDRE[q.etape], q.le))
            if visible(q.dre_code)
        ],
        clubs=sorted(
            (
                ClubResultatGenie(**clubs[c][0].model_dump(), a_jouer=etat.a_jouer(c))
                for c in etat.valides
                if c in clubs and visible(clubs[c][1])
            ),
            key=lambda c: (c.dre, c.nom),
        ),
    )


# Rencontres --------------------------------------------------------------------------------------------------


def _gagnant(points_a: int, points_b: int, club_a: UUID, club_b: UUID, designe: UUID | None) -> UUID:
    if points_a != points_b:
        return club_a if points_a > points_b else club_b
    if designe not in (club_a, club_b):
        raise Refus(EGALITE)
    return designe


async def _versement_actif(db: AsyncSession, edition_id: UUID) -> MouvementPoints | None:
    annulation = aliased(MouvementPoints)
    return await db.scalar(
        select(MouvementPoints)
        .where(
            MouvementPoints.action == CHAMPION_GENIE,
            MouvementPoints.cle.like(f"genie:{edition_id}:champion:%"),
            ~exists().where(annulation.annule_id == MouvementPoints.id),
        )
        .order_by(MouvementPoints.cree_le.desc())
        .limit(1)
    )


async def _couronner(db: AsyncSession, acces: Acces, edition: Edition, champion: UUID | None) -> None:
    """Le champion de l'édition et ses +200 points (ADR-0004) : un changement de gagnant de la finale annule le
    versement du premier, par une ligne négative, et verse au second sous une nouvelle clé. Un champion inchangé
    mais sans versement (club hors service, barème à 0 lors de la finale) est crédité à la correction suivante."""
    actif = await _versement_actif(db, edition.id)
    if edition.champion_club_id == champion and (champion is None or actif is not None):
        return
    if actif is not None:
        # Spec 079 : sans super-administrateur, la baisse du premier champion attend sa validation.
        await points.demander_annulation(
            db, actif, cause=CauseDemande.finale_corrigee, motif="Finale corrigée : le champion change.", acces=acces
        )
    edition.champion_club_id = champion
    if champion is not None:
        deja = await db.scalar(select(func.count()).where(MouvementPoints.cle.like(f"genie:{edition.id}:champion:%")))
        await points.crediter_club(
            db, CHAMPION_GENIE, champion, f"genie:{edition.id}:champion:{(deja or 0) + 1}",
            valide_par=acces.utilisateur.id,
        )  # fmt: skip
    await db.flush()


def _details(rencontre: Rencontre) -> dict[str, str]:
    return {
        "etape": rencontre.etape.value,
        "points": f"{rencontre.points_a}-{rencontre.points_b}",
        "gagnant_id": str(rencontre.gagnant_id),
    }


async def creer_rencontre(
    db: AsyncSession, acces: Acces, edition_id: UUID, entree: RencontreGenieEntree, ip: str
) -> RencontreGenieAdmin:
    edition = await _en_jeu(db, edition_id)
    _national_si(acces, entree.etape)
    clubs = await infos_clubs(db, (entree.club_a_id, entree.club_b_id))
    for club in (entree.club_a_id, entree.club_b_id):
        _dans_le_perimetre(acces, clubs[club][1] if club in clubs else None, CLUB_INTROUVABLE)
    plafond = MAX_PAR_ETAPE.get(entree.etape)
    if plafond is not None:
        deja = await db.scalar(
            select(func.count()).where(Rencontre.edition_id == edition.id, Rencontre.etape == entree.etape)
        )
        if (deja or 0) >= plafond:
            raise Refus(MESSAGES_MAX[entree.etape], 409)

    etat = await etat_resultats(db, edition.id)
    duo = (entree.club_a_id, entree.club_b_id)
    if any(club not in etat.valides for club in duo):
        raise Refus(NON_VALIDE)
    nationale = entree.etape in NATIONALES
    if not nationale and clubs[duo[0]][1] != clubs[duo[1]][1]:
        raise Refus(MEME_DRE)
    if any(not etat.qualifie(club, entree.etape) for club in duo):
        raise Refus(NON_QUALIFIE)
    if any(etat.rencontre_de(club, entree.etape) for club in duo):
        raise Refus(DEJA_JOUE, 409)
    if any(etat.plus_loin(club, entree.etape) for club in duo):
        raise Refus(DEJA_PLUS_LOIN, 409)

    rencontre = Rencontre(
        edition_id=edition.id, etape=entree.etape, groupe=entree.groupe or None,
        dre_code=None if nationale else clubs[duo[0]][1], joue_le=entree.joue_le, club_a_id=duo[0],
        club_b_id=duo[1], points_a=entree.points_a, points_b=entree.points_b,
        gagnant_id=_gagnant(entree.points_a, entree.points_b, *duo, entree.gagnant_id),
        saisie_par=acces.utilisateur.id,
    )  # fmt: skip
    db.add(rencontre)
    await db.flush()
    if rencontre.etape is Etape.finale:
        await _couronner(db, acces, edition, rencontre.gagnant_id)
    journaliser(
        db, "genie_rencontre_saisie", acces.utilisateur, cible_type="genie_rencontre", cible_id=rencontre.id,
        perimetre=rencontre.dre_code or "national", details=_details(rencontre), adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return _vue_rencontre(rencontre, clubs)


async def _rencontre_a_changer(db: AsyncSession, acces: Acces, rencontre_id: UUID) -> tuple[Rencontre, Edition]:
    edition_id = await db.scalar(select(Rencontre.edition_id).where(Rencontre.id == rencontre_id))
    if edition_id is None:
        raise Refus(RENCONTRE_INTROUVABLE, 404)
    # L'édition d'abord, puis la rencontre : le même ordre de verrous que la saisie.
    edition = await editions.lire(db, edition_id, verrouiller=True)
    rencontre = await db.scalar(select(Rencontre).where(Rencontre.id == rencontre_id).with_for_update())
    if rencontre is None:
        raise Refus(RENCONTRE_INTROUVABLE, 404)
    if not acces.national:
        if rencontre.dre_code is None:
            raise Refus(NATIONALE, 403)
        _dans_le_perimetre(acces, rencontre.dre_code, RENCONTRE_INTROUVABLE)
    if edition.close_le is not None:
        raise Refus(editions.CLOSE, 409)
    return rencontre, edition


async def modifier_rencontre(
    db: AsyncSession, acces: Acces, rencontre_id: UUID, entree: RencontreGenieModification, ip: str
) -> RencontreGenieAdmin:
    rencontre, edition = await _rencontre_a_changer(db, acces, rencontre_id)
    if rencontre.version != entree.version:
        raise Refus(RENCONTRE_CHANGEE, 409)
    gagnant = _gagnant(entree.points_a, entree.points_b, rencontre.club_a_id, rencontre.club_b_id, entree.gagnant_id)
    if gagnant != rencontre.gagnant_id and (await etat_resultats(db, edition.id)).plus_loin(
        rencontre.gagnant_id, rencontre.etape
    ):
        raise Refus(SUITE, 409)
    rencontre.points_a, rencontre.points_b, rencontre.gagnant_id = entree.points_a, entree.points_b, gagnant
    autres = entree.model_dump(exclude_unset=True, include={"groupe", "joue_le"})
    if "groupe" in autres:
        rencontre.groupe = autres["groupe"] or None
    if "joue_le" in autres:
        rencontre.joue_le = autres["joue_le"]
    await db.flush()
    if rencontre.etape is Etape.finale:
        await _couronner(db, acces, edition, gagnant)
    journaliser(
        db, "genie_rencontre_corrigee", acces.utilisateur, cible_type="genie_rencontre", cible_id=rencontre.id,
        perimetre=rencontre.dre_code or "national", details=_details(rencontre), adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return _vue_rencontre(rencontre, await infos_clubs(db, (rencontre.club_a_id, rencontre.club_b_id)))


async def supprimer_rencontre(db: AsyncSession, acces: Acces, rencontre_id: UUID, version: int, ip: str) -> None:
    rencontre, edition = await _rencontre_a_changer(db, acces, rencontre_id)
    if rencontre.version != version:
        raise Refus(RENCONTRE_CHANGEE, 409)
    if (await etat_resultats(db, edition.id)).plus_loin(rencontre.gagnant_id, rencontre.etape):
        raise Refus(SUITE, 409)
    if rencontre.etape is Etape.finale:
        await _couronner(db, acces, edition, None)
    journaliser(
        db, "genie_rencontre_supprimee", acces.utilisateur, cible_type="genie_rencontre", cible_id=rencontre.id,
        perimetre=rencontre.dre_code or "national", details=_details(rencontre), adresse_ip=ip,
    )  # fmt: skip
    await db.delete(rencontre)
    await db.commit()


# Qualifiés sans rencontre ------------------------------------------------------------------------------------


async def qualifier(
    db: AsyncSession, acces: Acces, edition_id: UUID, entree: QualificationGenieEntree, ip: str
) -> QualificationGenieAdmin:
    edition = await _en_jeu(db, edition_id)
    avant = precedente(entree.etape)
    if avant is None:
        raise Refus("La première étape ne demande qu'une inscription validée.")
    # Se qualifier pour une étape, c'est passer la précédente : une demi-finale ou la finale relèvent du national.
    _national_si(acces, avant)
    clubs = await infos_clubs(db, (entree.club_id,))
    _dans_le_perimetre(acces, clubs[entree.club_id][1] if clubs else None, CLUB_INTROUVABLE)
    etat = await etat_resultats(db, edition.id)
    if entree.club_id not in etat.valides:
        raise Refus("Seul un club dont l'inscription est validée se qualifie.")
    if etat.qualifie(entree.club_id, entree.etape):
        raise Refus("Ce club est déjà qualifié pour cette étape.", 409)
    if not etat.qualifie(entree.club_id, avant):
        raise Refus("Ce club n'est pas qualifié pour l'étape précédente.")
    if etat.rencontre_de(entree.club_id, avant) is not None:
        raise Refus("Ce club a perdu sa rencontre de l'étape précédente.")

    qualification = Qualification(
        edition_id=edition.id, etape=entree.etape, club_id=entree.club_id, dre_code=clubs[entree.club_id][1],
        motif=entree.motif, par=acces.utilisateur.id, le=datetime.now(UTC),
    )  # fmt: skip
    db.add(qualification)
    await db.flush()
    journaliser(
        db, "genie_qualification_ajoutee", acces.utilisateur, cible_type="genie_qualification",
        cible_id=qualification.id, perimetre=qualification.dre_code,
        details={"etape": entree.etape.value, "club_id": str(entree.club_id)}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return _vue_qualification(qualification, clubs)


async def retirer_qualification(db: AsyncSession, acces: Acces, qualification_id: UUID, ip: str) -> None:
    edition_id = await db.scalar(select(Qualification.edition_id).where(Qualification.id == qualification_id))
    if edition_id is None:
        raise Refus(QUALIFICATION_INTROUVABLE, 404)
    edition = await editions.lire(db, edition_id, verrouiller=True)
    qualification = await db.get(Qualification, qualification_id)
    if qualification is None:
        raise Refus(QUALIFICATION_INTROUVABLE, 404)
    # Hors de sa région, une DRE ne doit pas apprendre que la qualification existe : 404 avant 403.
    _dans_le_perimetre(acces, qualification.dre_code, QUALIFICATION_INTROUVABLE)
    avant = precedente(qualification.etape)
    if avant is not None:
        _national_si(acces, avant)
    if edition.close_le is not None:
        raise Refus(editions.CLOSE, 409)
    etat = await etat_resultats(db, edition.id)
    club = qualification.club_id
    if etat.rencontre_de(club, qualification.etape) is not None or etat.plus_loin(club, qualification.etape):
        raise Refus("Ce club a déjà joué cette étape, ou plus loin : retire d'abord ses résultats suivants.", 409)
    journaliser(
        db, "genie_qualification_retiree", acces.utilisateur, cible_type="genie_qualification",
        cible_id=qualification.id, perimetre=qualification.dre_code,
        details={"etape": qualification.etape.value, "club_id": str(club)}, adresse_ip=ip,
    )  # fmt: skip
    await db.delete(qualification)
    await db.commit()


# Clôture -----------------------------------------------------------------------------------------------------


async def clore(
    db: AsyncSession, acces: Acces, edition_id: UUID, entree: ClotureGenieEntree, ip: str
) -> EditionGenieAdmin:
    edition = await editions.lire(db, edition_id, verrouiller=True)
    if edition.version != entree.version:
        raise Refus(editions.CHANGEE, 409)
    if edition.close_le is not None:
        raise Refus(editions.CLOSE, 409)
    if edition.champion_club_id is None:
        raise Refus(SANS_CHAMPION, 409)
    edition.close_le = datetime.now(UTC)
    edition.close_par = acces.utilisateur.id
    await db.flush()
    journaliser(
        db, "genie_edition_close", acces.utilisateur, cible_type="genie_edition", cible_id=edition.id,
        perimetre="national", details={"numero": edition.numero, "champion_id": str(edition.champion_club_id)},
        adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await editions.detail(db, acces, edition.id)


# Joueurs primés ----------------------------------------------------------------------------------------------


def _joueurs(edition_id: UUID) -> Select[tuple[UUID, str, str, str, str]]:
    """Les élèves inscrits par un club validé de l'édition, avec leur club."""
    return (
        select(Utilisateur.id, Utilisateur.prenom, Utilisateur.nom, Eleve.pseudonyme, Club.nom)
        .join(Eleve, Eleve.utilisateur_id == Utilisateur.id)
        .join(Participant, Participant.eleve_id == Utilisateur.id)
        .join(Inscription, Inscription.id == Participant.inscription_id)
        .join(Club, Club.id == Inscription.club_id)
        .where(Participant.edition_id == edition_id, Inscription.etat == EtatInscriptionGenie.validee)
    )


async def liste_primes(db: AsyncSession, acces: Acces, edition_id: UUID) -> PrimesGenieAdmin:
    await editions.lire(db, edition_id)
    joueurs = {
        eleve_id: CandidatPrimeGenie(eleve_id=eleve_id, nom=f"{prenom} {nom}", pseudonyme=pseudo, club=club)
        for eleve_id, prenom, nom, pseudo, club in await db.execute(
            _joueurs(edition_id).where(editions.filtre_perimetre(acces))
        )
    }
    primes = (
        await db.scalars(select(Prime).where(Prime.edition_id == edition_id).order_by(Prime.rang, Prime.le))
    ).all()
    return PrimesGenieAdmin(
        primes=[
            PrimeGenieAdmin(**joueurs[p.eleve_id].model_dump(), id=p.id, distinction=p.distinction, rang=p.rang)
            for p in primes
            if p.eleve_id in joueurs
        ],
        candidats=sorted(joueurs.values(), key=lambda c: (c.club, c.pseudonyme)),
    )


async def primer(db: AsyncSession, acces: Acces, edition_id: UUID, entree: PrimeGenieEntree, ip: str) -> None:
    """Sans réponse : le nom de l'élève reste réservé à la lecture (droit « consulter »), que le site recharge."""
    edition = await _ouverte_aux_resultats(db, edition_id)
    joueur = (await db.execute(_joueurs(edition.id).where(Utilisateur.id == entree.eleve_id))).first()
    if joueur is None:
        raise Refus("Ce joueur n'est pas inscrit par un club validé de cette édition.")
    deja = await db.scalar(
        select(Prime.id).where(
            Prime.edition_id == edition.id, Prime.eleve_id == entree.eleve_id, Prime.distinction == entree.distinction
        )
    )
    if deja is not None:
        raise Refus("Ce joueur a déjà cette distinction.", 409)
    prime = Prime(
        edition_id=edition.id, eleve_id=entree.eleve_id, distinction=entree.distinction, rang=entree.rang,
        par=acces.utilisateur.id, le=datetime.now(UTC),
    )  # fmt: skip
    db.add(prime)
    await db.flush()
    journaliser(
        db, "genie_prime_ajoute", acces.utilisateur, cible_type="genie_prime", cible_id=prime.id,
        perimetre="national", details={"eleve_id": str(entree.eleve_id), "rang": entree.rang}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()


async def retirer_prime(db: AsyncSession, acces: Acces, prime_id: UUID, ip: str) -> None:
    edition_id = await db.scalar(select(Prime.edition_id).where(Prime.id == prime_id))
    if edition_id is None:
        raise Refus(PRIME_INTROUVABLE, 404)
    await _ouverte_aux_resultats(db, edition_id)
    prime = await db.get(Prime, prime_id)
    if prime is None:
        raise Refus(PRIME_INTROUVABLE, 404)
    journaliser(
        db, "genie_prime_retire", acces.utilisateur, cible_type="genie_prime", cible_id=prime.id,
        perimetre="national", details={"eleve_id": str(prime.eleve_id)}, adresse_ip=ip,
    )  # fmt: skip
    await db.execute(delete(Prime).where(Prime.id == prime.id))
    await db.commit()
