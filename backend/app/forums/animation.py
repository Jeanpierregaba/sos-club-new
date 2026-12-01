"""Signalements, retraits et exclusions (spec 058). Un encadreur décide pour les messages d'élèves de son club ; jamais
pour son propre message ni celui d'un collègue : l'équipe seule en décide."""

from datetime import UTC, datetime
from uuid import UUID, uuid7

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.journal import journaliser
from app.clubs import activation
from app.clubs.requetes import encadreurs_actifs
from app.comptes.inscription import Refus
from app.comptes.models import Role, Utilisateur
from app.eleves.models import Eleve
from app.forums import acces, vues
from app.forums.contact import refuser_les_coordonnees
from app.forums.models import EtatMessage, EtatSignalement, Forum, ForumExclusion, ForumMessage, ForumSignalement
from app.forums.schemas import (
    LIBELLES_MOTIFS,
    AnimationForum,
    ExclusionAnimee,
    MotifAnimation,
    RetraitEntree,
    SignalementAnime,
)
from app.forums.service import detail, lien, lien_prive
from app.forums.vues import MESSAGE_FORUM
from app.moderation.models import Contenu
from app.moderation.service import Introuvable
from app.notifications.service import notifier

SIGNALEMENTS_PAR_JOUR = 10
VIOLATION_UNICITE = "23505"
DEJA_SIGNALE = "Tu as déjà signalé ce message : merci."
LE_TIEN = "C'est ton message : tu peux le retirer, pas le signaler."
A_L_EQUIPE = "Ce message n'est pas d'un élève : l'équipe nationale en décide."
DEJA_DECIDE = "Ce message a déjà été traité : recharge la page."


def _peut_signaler(droits: acces.Droits) -> None:
    if not droits.signaler:
        raise Refus(droits.raison or "", 403)


async def _enregistrer(
    db: AsyncSession, utilisateur: Utilisateur, forum: Forum, motif: str, *, message_id: UUID | None = None,
    contenu_id: UUID | None = None,
) -> None:  # fmt: skip
    maintenant = datetime.now(UTC)
    debut = maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
    du_jour = await db.scalar(
        select(func.count()).where(ForumSignalement.par == utilisateur.id, ForumSignalement.cree_le >= debut)
    )
    if (du_jour or 0) >= SIGNALEMENTS_PAR_JOUR:
        raise Refus(f"Tu as déjà fait {SIGNALEMENTS_PAR_JOUR} signalements aujourd'hui : préviens un encadreur.", 429)
    db.add(
        ForumSignalement(
            id=uuid7(), forum_id=forum.id, message_id=message_id, contenu_id=contenu_id, par=utilisateur.id,
            motif=motif, cree_le=maintenant,
        )
    )  # fmt: skip
    try:
        await db.flush()
    except IntegrityError as erreur:
        await db.rollback()
        if getattr(erreur.orig, "sqlstate", None) != VIOLATION_UNICITE:
            raise
        raise Refus(DEJA_SIGNALE, 409) from None


async def signaler_prive(db: AsyncSession, utilisateur: Utilisateur, message_id: UUID, motif: str) -> None:
    refuser_les_coordonnees(motif)
    await acces.verrouiller_auteur(db, utilisateur)
    message = await db.get(ForumMessage, message_id)
    if message is None:
        raise Introuvable
    forum, droits = await acces.forum_prive(db, utilisateur, message.forum_id)
    _peut_signaler(droits)
    message = await db.get(ForumMessage, message_id, with_for_update=True, populate_existing=True)
    assert message is not None
    if message.etat is EtatMessage.retire:
        raise Refus(DEJA_DECIDE, 409)
    if message.auteur_id == utilisateur.id:
        raise Refus(LE_TIEN, 409)
    await _enregistrer(db, utilisateur, forum, motif, message_id=message.id)
    # Rétabli une fois, il n'est plus masqué : signaler ne permet pas de faire taire quelqu'un.
    if message.etat is EtatMessage.visible and message.retabli_le is None:
        message.etat = EtatMessage.masque
        auteur = await db.get(Utilisateur, message.auteur_id) if message.auteur_id else None
        if auteur is None or auteur.role is Role.eleve:
            for encadreur in (await db.scalars(encadreurs_actifs(forum.club_id))).all():
                if encadreur != utilisateur.id:
                    notifier(
                        db, encadreur, "forum_signalement", f"Un message est signalé : {forum.titre}"[:200],
                        "Il est masqué en attendant ta décision.", f"/mes-forums/{forum.id}",
                    )  # fmt: skip
    await db.commit()


async def signaler_public(db: AsyncSession, utilisateur: Utilisateur, contenu_id: UUID, motif: str) -> None:
    """Un message public a déjà été relu : il reste, et l'équipe décide."""
    refuser_les_coordonnees(motif)
    await acces.verrouiller_auteur(db, utilisateur)
    contenu = await db.get(Contenu, contenu_id)
    if contenu is None or contenu.type != MESSAGE_FORUM or contenu.version_publiee_id is None:
        raise Introuvable
    forum = await db.scalar(select(Forum).where(Forum.contenu_id == contenu.parent_id))
    if forum is None:
        raise Introuvable
    forum, droits = await acces.forum_public(db, utilisateur, forum.id)
    _peut_signaler(droits)
    if contenu.auteur_id == utilisateur.id:
        raise Refus(LE_TIEN, 409)
    await _enregistrer(db, utilisateur, forum, motif, contenu_id=contenu.id)
    await db.commit()


# Décisions ------------------------------------------------------------------------------------------------------


async def _clore_signalements(db: AsyncSession, message_id: UUID, etat: EtatSignalement, par: Utilisateur) -> int:
    clos = await db.execute(
        update(ForumSignalement)
        .where(ForumSignalement.message_id == message_id, ForumSignalement.etat == EtatSignalement.en_attente)
        .values(etat=etat, decide_par=par.id, decide_le=datetime.now(UTC))
    )
    return clos.rowcount  # type: ignore[attr-defined, no-any-return]


async def retirer_message(
    db: AsyncSession,
    message: ForumMessage,
    forum: Forum,
    par: Utilisateur,
    role: str,
    motif: str,
    lu: EtatMessage,
    ip: str,
) -> None:
    """À appeler sur un message verrouillé. `lu` : son état quand la personne a décidé."""
    if message.etat is not lu:
        raise Refus(DEJA_DECIDE, 409)
    message.etat = EtatMessage.retire
    message.retire_le = datetime.now(UTC)
    message.retire_par = par.id
    message.motif = motif
    await _clore_signalements(db, message.id, EtatSignalement.confirme, par)
    if message.auteur_id is not None and await acces.est_du_club(db, message.auteur_id, forum.club_id):
        notifier(
            db, message.auteur_id, "forum_message_retire", f"Ton message a été retiré : {forum.titre}"[:200], motif,
            lien_prive(forum.id),
        )  # fmt: skip
    journaliser(
        db, "forum_message_retire", par, cible_type="forum_message", cible_id=message.id,
        perimetre=await activation.dre_du_club(db, forum.club_id),
        details={"forum_id": str(forum.id), "par": role}, adresse_ip=ip,
    )  # fmt: skip


async def retablir_message(
    db: AsyncSession, message: ForumMessage, forum: Forum, par: Utilisateur, role: str, ip: str
) -> None:
    """Rien à reprocher au message : il redevient visible, ou le reste s'il avait déjà été rétabli."""
    clos = await _clore_signalements(db, message.id, EtatSignalement.rejete, par)
    if not clos and message.etat is not EtatMessage.masque:
        raise Refus(DEJA_DECIDE, 409)
    if message.etat is EtatMessage.masque:
        message.etat = EtatMessage.visible
        message.retabli_le = datetime.now(UTC)
        if message.auteur_id is not None and await acces.est_du_club(db, message.auteur_id, forum.club_id):
            notifier(
                db, message.auteur_id, "forum_message_retabli", f"Ton message est rétabli : {forum.titre}"[:200],
                "Il avait été caché après un signalement.", lien_prive(forum.id),
            )  # fmt: skip
    journaliser(
        db, "forum_message_retabli", par, cible_type="forum_message", cible_id=message.id,
        perimetre=await activation.dre_du_club(db, forum.club_id),
        details={"forum_id": str(forum.id), "par": role}, adresse_ip=ip,
    )  # fmt: skip


async def _message_anime(db: AsyncSession, utilisateur: Utilisateur, message_id: UUID) -> tuple[ForumMessage, Forum]:
    """Le message d'un élève, dans un forum privé de son club, verrouillé."""
    message = await db.get(ForumMessage, message_id)
    if message is None:
        raise Introuvable
    forum = await acces.forum_anime(db, utilisateur, message.forum_id)
    message = await db.get(ForumMessage, message_id, with_for_update=True, populate_existing=True)
    assert message is not None
    auteur = await db.get(Utilisateur, message.auteur_id) if message.auteur_id else None
    # Un compte supprimé a pu être celui d'un encadreur.
    if auteur is None or auteur.role is not Role.eleve:
        raise Refus(A_L_EQUIPE, 403)
    return message, forum


async def retirer(db: AsyncSession, utilisateur: Utilisateur, message_id: UUID, entree: RetraitEntree, ip: str) -> None:
    message, forum = await _message_anime(db, utilisateur, message_id)
    await retirer_message(
        db, message, forum, utilisateur, "encadreur", LIBELLES_MOTIFS[entree.motif], EtatMessage(entree.etat), ip
    )
    await db.commit()


async def retablir(db: AsyncSession, utilisateur: Utilisateur, message_id: UUID, ip: str) -> None:
    message, forum = await _message_anime(db, utilisateur, message_id)
    await retablir_message(db, message, forum, utilisateur, "encadreur", ip)
    await db.commit()


# Exclusions -----------------------------------------------------------------------------------------------------


async def _auteur_du_message(db: AsyncSession, forum: Forum, message_id: UUID) -> UUID | None:
    if forum.contenu_id is None:
        message = await db.get(ForumMessage, message_id)
        return message.auteur_id if message is not None and message.forum_id == forum.id else None
    contenu = await db.get(Contenu, message_id)
    en_ligne = contenu is not None and contenu.version_publiee_id is not None
    if contenu is None or not en_ligne or contenu.parent_id != forum.contenu_id or contenu.type != MESSAGE_FORUM:
        return None
    return contenu.auteur_id


async def exclure_du_forum(
    db: AsyncSession, forum: Forum, message_id: UUID, par: Utilisateur, role: str, motif: str, ip: str
) -> None:
    auteur_id = await _auteur_du_message(db, forum, message_id)
    auteur = await db.get(Utilisateur, auteur_id) if auteur_id else None
    if auteur is None:
        raise Introuvable
    if auteur.role is not Role.eleve:
        raise Refus(A_L_EQUIPE, 403)
    if role == "equipe":
        # La décision de l'équipe remplace celle d'un encadreur, qui pourrait la lever.
        await db.execute(
            update(ForumExclusion)
            .where(
                ForumExclusion.forum_id == forum.id,
                ForumExclusion.eleve_id == auteur.id,
                ForumExclusion.levee_le.is_(None),
                ForumExclusion.par.in_(select(Utilisateur.id).where(Utilisateur.role != Role.admin)),
            )
            .values(levee_le=datetime.now(UTC))
        )
    db.add(ForumExclusion(id=uuid7(), forum_id=forum.id, eleve_id=auteur.id, par=par.id, motif=motif))
    try:
        await db.flush()
    except IntegrityError as erreur:
        await db.rollback()
        if getattr(erreur.orig, "sqlstate", None) != VIOLATION_UNICITE:
            raise
        raise Refus("Cet élève est déjà exclu de ce forum.", 409) from None
    if forum.contenu_id is not None or await acces.est_du_club(db, auteur.id, forum.club_id):
        titre = (await vues.sujets(db, [forum])).get(forum.id, ("", "", ""))[0]
        notifier(
            db, auteur.id, "forum_exclusion", f"Tu ne peux plus écrire dans un forum : {titre}"[:200], motif,
            lien(forum),
        )  # fmt: skip
    journaliser(
        db, "forum_exclusion", par, cible_type="utilisateur", cible_id=auteur.id,
        perimetre=await activation.dre_du_club(db, forum.club_id),
        details={"forum_id": str(forum.id), "par": role}, adresse_ip=ip,
    )  # fmt: skip


async def exclure(
    db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, message_id: UUID, motif: MotifAnimation, ip: str
) -> None:
    forum = await acces.forum_anime(db, utilisateur, forum_id)
    await exclure_du_forum(db, forum, message_id, utilisateur, "encadreur", LIBELLES_MOTIFS[motif], ip)
    await db.commit()


async def readmettre(db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, exclusion_id: UUID, ip: str) -> None:
    forum = await acces.forum_anime(db, utilisateur, forum_id)
    exclusion = await _exclusion(db, forum, exclusion_id)
    auteur = await db.get(Utilisateur, exclusion.par) if exclusion.par else None
    if auteur is not None and auteur.role is Role.admin:
        raise Refus("L'équipe nationale a décidé de cette exclusion : elle seule peut la lever.", 403)
    await lever(db, forum, exclusion, utilisateur, "encadreur", ip)
    await db.commit()


async def _exclusion(db: AsyncSession, forum: Forum, exclusion_id: UUID) -> ForumExclusion:
    exclusion = await db.get(ForumExclusion, exclusion_id, with_for_update=True, populate_existing=True)
    if exclusion is None or exclusion.forum_id != forum.id or exclusion.levee_le is not None:
        raise Introuvable
    return exclusion


async def lever_par_l_equipe(
    db: AsyncSession, forum: Forum, exclusion_id: UUID, utilisateur: Utilisateur, ip: str
) -> None:
    await lever(db, forum, await _exclusion(db, forum, exclusion_id), utilisateur, "equipe", ip)


async def lever(
    db: AsyncSession, forum: Forum, exclusion: ForumExclusion, utilisateur: Utilisateur, role: str, ip: str
) -> None:
    exclusion.levee_le = datetime.now(UTC)
    if forum.contenu_id is not None or await acces.est_du_club(db, exclusion.eleve_id, forum.club_id):
        notifier(
            db, exclusion.eleve_id, "forum_exclusion", "Tu peux de nouveau écrire dans un forum", None, lien(forum)
        )
    journaliser(
        db, "forum_exclusion_levee", utilisateur, cible_type="utilisateur", cible_id=exclusion.eleve_id,
        perimetre=await activation.dre_du_club(db, forum.club_id), details={"forum_id": str(forum.id), "par": role},
        adresse_ip=ip,
    )  # fmt: skip


async def exclusions(db: AsyncSession, forum: Forum) -> list[ExclusionAnimee]:
    lignes = await db.execute(
        select(ForumExclusion, Eleve.pseudonyme, Utilisateur.role)
        .outerjoin(Eleve, Eleve.utilisateur_id == ForumExclusion.eleve_id)
        .outerjoin(Utilisateur, Utilisateur.id == ForumExclusion.par)
        .where(ForumExclusion.forum_id == forum.id, ForumExclusion.levee_le.is_(None))
        .order_by(ForumExclusion.cree_le)
    )
    return [
        ExclusionAnimee(
            id=e.id,
            pseudonyme=pseudonyme or "Un élève",
            motif=e.motif,
            cree_le=e.cree_le,
            par_equipe=role == Role.admin,
        )
        for e, pseudonyme, role in lignes.all()
    ]


# Le tableau de l'animateur ----------------------------------------------------------------------------------------


async def tableau(db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID) -> AnimationForum:
    forum = await acces.forum_anime(db, utilisateur, forum_id)
    if forum.contenu_id is not None and not await acces.en_ligne(db, forum):
        raise Introuvable
    lignes = (
        await db.execute(
            select(
                ForumMessage,
                func.array_agg(ForumSignalement.motif),
                func.count(),
                func.min(ForumSignalement.cree_le),
                # Un message d'encadreur se montre, mais l'équipe seule en décide.
                func.min(Utilisateur.role),
            )
            .join(ForumSignalement, ForumSignalement.message_id == ForumMessage.id)
            .outerjoin(Utilisateur, Utilisateur.id == ForumMessage.auteur_id)
            .where(
                ForumMessage.forum_id == forum.id,
                ForumMessage.etat != EtatMessage.retire,
                ForumSignalement.etat == EtatSignalement.en_attente,
            )
            .group_by(ForumMessage.id)
            .order_by(func.min(ForumSignalement.cree_le))
        )
    ).all()
    signatures = await vues.signatures(db, {m.auteur_id for m, *_ in lignes if m.auteur_id})
    signalements = [
        SignalementAnime(
            id=m.id,
            message_id=m.id,
            texte=m.texte,
            signature=signatures.get(m.auteur_id, vues.INCONNU) if m.auteur_id else vues.INCONNU,
            motifs=motifs,
            nombre=nombre,
            signale_le=signale_le,
            masque=m.etat is EtatMessage.masque,
            decidable=role == Role.eleve,
        )
        for m, motifs, nombre, signale_le, role in lignes
    ]
    _, droits = (
        await acces.forum_prive(db, utilisateur, forum_id)
        if forum.contenu_id is None
        else await acces.forum_public(db, utilisateur, forum_id)
    )
    return AnimationForum(
        forum=await detail(db, forum, droits),
        signalements=signalements,
        exclusions=await exclusions(db, forum),
    )
