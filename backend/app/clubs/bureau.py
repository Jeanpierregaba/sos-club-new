"""Présidence et bureau d'un club (spec 053, ADR-0016).

Un encadreur actif du club désigne le président et attribue les postes, avec effet immédiat. L'équipe ne désigne le
président que dans un club sans encadrant actif. Toutes les écritures se font sous le verrou du club, pris avant celui
de l'adhésion : deux décisions simultanées se suivent, sans interblocage.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.clubs import activation, postes
from app.clubs.espace import transferer_contenus
from app.clubs.membres_admin import club_sans_encadreur
from app.clubs.models import Adhesion, Club, ClubPassation, EtatAdhesion, EtatPassation, Poste, PosteBureau
from app.clubs.requetes import liberer_poste, poste_de
from app.comptes.inscription import Refus
from app.comptes.models import StatutCompte, Utilisateur
from app.eleves import statut
from app.eleves.models import Eleve
from app.notifications.service import notifier

LIEN = "/mon-club"
# `notification.titre` : un intitulé d'axe et un long nom de club ne doivent pas faire échouer l'attribution.
TITRE_MAX = 200


async def _intitule(db: AsyncSession, poste: Poste, eleve_id: UUID) -> str:
    """Le poste accordé à l'élève, en minuscule pour une phrase : « Tu es trésorière générale de … » (spec 072)."""
    sexe = await postes.sexe_de(db, eleve_id)
    return postes.en_phrase(postes.intitule(poste, sexe, await postes.noms_des_axes(db)))


async def _membre(db: AsyncSession, club: Club, affiliation_id: UUID) -> tuple[Adhesion, Eleve]:
    """L'élève confirmé du club, verrouillé : compte actif, et fiche d'adhésion à jour."""
    adhesion = await db.scalar(
        select(Adhesion)
        .where(Adhesion.id == affiliation_id, Adhesion.club_id == club.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if adhesion is None:
        raise Refus("Cet élève est introuvable dans ton club.", 404)
    compte = await db.get(Utilisateur, adhesion.eleve_id)
    eleve = await db.get(Eleve, adhesion.eleve_id)
    if (
        adhesion.etat is not EtatAdhesion.active
        or compte is None
        or eleve is None
        or compte.statut is not StatutCompte.actif
    ):
        raise Refus("Choisis un élève confirmé du club, dont le compte est actif.", 409)
    if (await statut.droits(db, compte)).restreint:
        raise Refus("Le compte de cet élève est restreint : il doit d'abord compléter sa fiche d'adhésion.", 409)
    return adhesion, eleve


async def designer_president(
    db: AsyncSession, club: Club, affiliation_id: UUID, auteur: Utilisateur, par: str, adresse_ip: str
) -> None:
    """Le membre devient président aussitôt ; l'ancien redevient simple membre. Le club est verrouillé par l'appelant,
    qui valide la transaction."""
    adhesion, eleve = await _membre(db, club, affiliation_id)
    avant = club.president_id
    if avant == adhesion.eleve_id:
        raise Refus("Cet élève est déjà président du club.", 409)
    # Spec 033 (point 14) : un premier président ne se nomme que dans un club en service.
    if avant is None and not activation.est_en_service(club):
        raise Refus("Le club doit être actif pour recevoir un président.", 409)
    club.president_id = adhesion.eleve_id
    # Les actualités et propositions du club passent au nouveau président (spec 026) : l'ancien perd la main.
    await transferer_contenus(db, club.id, adhesion.eleve_id)
    # Un élève n'a qu'un poste : celui du nouveau président se libère.
    poste_libere = await liberer_poste(db, adhesion.id, auteur.id)
    instant = datetime.now(UTC)
    db.add(
        ClubPassation(
            club_id=club.id, successeur_id=adhesion.eleve_id, propose_par=auteur.id, etat=EtatPassation.validee,
            decide_le=instant, decide_par=auteur.id,
        )
    )  # fmt: skip
    journaliser(
        db,
        "club_passation",
        auteur,
        cible_type="club",
        cible_id=club.id,
        perimetre=await activation.dre_du_club(db, club.id),
        details={
            "avant": str(avant) if avant else None,
            "apres": str(adhesion.eleve_id),
            "apres_pseudonyme": eleve.pseudonyme,
            "par": par,
            "poste_libere": poste_libere,
        },
        adresse_ip=adresse_ip,
    )
    notifier(
        db, adhesion.eleve_id, "club_president", f"Tu présides {club.nom}",
        "Tu gères maintenant l'espace de ton club.", LIEN,
    )  # fmt: skip
    if avant is not None:
        notifier(
            db, avant, "club_president", f"{club.nom} a un nouveau président",
            "Tu restes membre du club, sans en gérer l'espace.", LIEN,
        )  # fmt: skip
    await db.flush()


async def designer_par_lequipe(
    db: AsyncSession, acces: Acces, club_id: UUID, affiliation_id: UUID, adresse_ip: str
) -> None:
    club = await club_sans_encadreur(db, acces, club_id)
    await designer_president(db, club, affiliation_id, acces.utilisateur, "collaborateur", adresse_ip)
    await db.commit()


async def attribuer(
    db: AsyncSession, club: Club, poste: Poste, affiliation_id: UUID, auteur: Utilisateur, adresse_ip: str
) -> None:
    """Attribue le poste, en remplaçant son titulaire. Le club est verrouillé par l'appelant."""
    if poste in postes.ANCIENS:
        raise Refus("Ce poste ne fait plus partie du bureau.", 422)
    adhesion, _ = await _membre(db, club, affiliation_id)
    if adhesion.eleve_id == club.president_id:
        raise Refus("Le président ne peut pas avoir un autre poste.", 409)
    actuel = await poste_de(db, adhesion.id)
    if actuel is not None:
        if actuel.poste is poste:
            raise Refus("Cet élève a déjà ce poste.", 409)
        deja = await _intitule(db, actuel.poste, adhesion.eleve_id)
        raise Refus(f"Cet élève a déjà un poste ({deja}) : retire-le d'abord.", 409)
    avant = await _retirer(db, club, poste, auteur)
    db.add(PosteBureau(club_id=club.id, adhesion_id=adhesion.id, poste=poste, attribue_par=auteur.id))
    await _journaliser(db, club, "club_poste_attribue", poste, auteur, avant, adhesion.eleve_id, adresse_ip)
    notifier(
        db, adhesion.eleve_id, "club_poste",
        f"Tu es {await _intitule(db, poste, adhesion.eleve_id)} de {club.nom}"[:TITRE_MAX],
        "Un encadrant de ton club t'a confié ce poste du bureau.", LIEN,
    )  # fmt: skip
    await db.flush()


async def retirer(db: AsyncSession, club: Club, poste: Poste, auteur: Utilisateur, adresse_ip: str) -> None:
    avant = await _retirer(db, club, poste, auteur)
    if avant is None:
        raise Refus("Ce poste est déjà libre.", 409)
    await _journaliser(db, club, "club_poste_retire", poste, auteur, avant, None, adresse_ip)
    await db.flush()


async def _retirer(db: AsyncSession, club: Club, poste: Poste, auteur: Utilisateur) -> UUID | None:
    """Libère le poste et renvoie l'élève qui l'avait, prévenu."""
    ligne = await db.scalar(
        select(PosteBureau).where(
            PosteBureau.club_id == club.id, PosteBureau.poste == poste, PosteBureau.retire_le.is_(None)
        )
    )
    if ligne is None:
        return None
    adhesion = await db.get_one(Adhesion, ligne.adhesion_id)
    ligne.retire_le = datetime.now(UTC)
    ligne.retire_par = auteur.id
    notifier(
        db, adhesion.eleve_id, "club_poste",
        f"Tu n'es plus {await _intitule(db, poste, adhesion.eleve_id)} de {club.nom}"[:TITRE_MAX],
        "Un encadrant de ton club a changé le bureau.", LIEN,
    )  # fmt: skip
    # L'index unique ne voit le poste libre qu'une fois le retrait écrit.
    await db.flush()
    return adhesion.eleve_id


async def _journaliser(
    db: AsyncSession, club: Club, action: str, poste: Poste, auteur: Utilisateur, avant: UUID | None,
    apres: UUID | None, adresse_ip: str,
) -> None:  # fmt: skip
    journaliser(
        db,
        action,
        auteur,
        cible_type="club",
        cible_id=club.id,
        perimetre=await activation.dre_du_club(db, club.id),
        details={
            "poste": poste.value,
            "avant": str(avant) if avant else None,
            "apres": str(apres) if apres else None,
        },
        adresse_ip=adresse_ip,
    )
