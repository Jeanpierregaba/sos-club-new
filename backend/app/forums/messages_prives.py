"""Messages d'un forum privé (spec 058) : visibles aussitôt des membres et encadrants du club, d'eux seuls."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.forums import acces, vues
from app.forums.contact import refuser_les_coordonnees
from app.forums.models import EtatMessage, EtatSignalement, Forum, ForumMessage, ForumSignalement
from app.forums.schemas import MessageEntree, MessageForum, PageMessages
from app.forums.service import lien
from app.moderation.service import Introuvable
from app.notifications.service import notifier

PAR_JOUR = 100
PAR_PAGE = 50
# Un double clic, ou un réseau qui renvoie la requête, ne fait qu'un message.
DELAI_DOUBLON = timedelta(minutes=1)
INDISPONIBLE = "Le message auquel tu réponds n'est plus disponible."


async def _vues(db: AsyncSession, utilisateur: Utilisateur, messages: list[ForumMessage]) -> list[MessageForum]:
    auteurs = {m.auteur_id for m in messages if m.auteur_id}
    signatures = await vues.signatures(db, auteurs)
    signales = set(
        await db.scalars(
            select(ForumSignalement.message_id).where(
                ForumSignalement.message_id.in_([m.id for m in messages]), ForumSignalement.par == utilisateur.id
            )
        )
    )
    resultat = []
    for m in messages:
        mien = m.auteur_id == utilisateur.id
        signature = signatures.get(m.auteur_id, vues.INCONNU) if m.auteur_id else vues.INCONNU
        # Masqué ou retiré : sa place reste dans le fil, sans texte ni signature, pour tous ; l'auteur lit le motif.
        lisible = m.etat is EtatMessage.visible
        resultat.append(
            MessageForum(
                id=m.id,
                texte=m.texte if lisible else None,
                etat=m.etat,
                signature=signature if lisible else None,
                animateur=lisible and signature.profil == "encadreur",
                mien=mien,
                reponse_a=m.reponse_a,
                cree_le=m.cree_le,
                signale=m.id in signales,
                motif=m.motif if mien else None,
                retire_par_auteur=m.etat is EtatMessage.retire and m.retire_par == m.auteur_id,
            )
        )
    return resultat


async def lister(db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, page: int) -> PageMessages:
    forum, _ = await acces.forum_prive(db, utilisateur, forum_id)
    total = (await db.scalar(select(func.count()).where(ForumMessage.forum_id == forum.id))) or 0
    messages = list(
        (
            await db.scalars(
                select(ForumMessage)
                .where(ForumMessage.forum_id == forum.id)
                .order_by(ForumMessage.id)
                .offset((page - 1) * PAR_PAGE)
                .limit(PAR_PAGE)
            )
        ).all()
    )
    return PageMessages(
        messages=await _vues(db, utilisateur, messages), total=total, page=page, pages=max(1, -(-total // PAR_PAGE))
    )


async def _parent(db: AsyncSession, forum: Forum, reponse_a: UUID | None) -> ForumMessage | None:
    """Le message auquel on répond, verrouillé : un retrait en cours attend. Un seul niveau : répondre à une réponse
    répond au message d'origine."""
    if reponse_a is None:
        return None
    parent = await db.get(ForumMessage, reponse_a, with_for_update={"read": True}, populate_existing=True)
    if parent is None or parent.forum_id != forum.id or parent.etat is not EtatMessage.visible:
        raise Refus(INDISPONIBLE, 409)
    return parent


async def envoyer(
    db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, entree: MessageEntree
) -> tuple[MessageForum, bool]:
    await acces.verrouiller_auteur(db, utilisateur)
    forum, droits = await acces.forum_prive(db, utilisateur, forum_id, verrouiller=True)
    if droits.raison is not None:
        raise Refus(droits.raison, 403)
    refuser_les_coordonnees(entree.texte)
    maintenant = datetime.now(UTC)
    parent = await _parent(db, forum, entree.reponse_a)
    origine = (parent.reponse_a or parent.id) if parent else None
    doublon = await db.scalar(
        select(ForumMessage)
        .where(
            ForumMessage.forum_id == forum.id,
            ForumMessage.auteur_id == utilisateur.id,
            ForumMessage.texte == entree.texte,
            ForumMessage.reponse_a.is_not_distinct_from(origine),
            ForumMessage.etat == EtatMessage.visible,
            ForumMessage.cree_le > maintenant - DELAI_DOUBLON,
        )
        .limit(1)
    )
    if doublon is not None:
        return (await _vues(db, utilisateur, [doublon]))[0], False
    debut = maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
    envoyes = await db.scalar(
        select(func.count()).where(ForumMessage.auteur_id == utilisateur.id, ForumMessage.cree_le >= debut)
    )
    if (envoyes or 0) >= PAR_JOUR:
        raise Refus(f"Tu as déjà envoyé {PAR_JOUR} messages aujourd'hui : réessaie demain.", 429)
    message = ForumMessage(
        id=uuid7(), forum_id=forum.id, auteur_id=utilisateur.id, texte=entree.texte, etat=EtatMessage.visible,
        reponse_a=origine, cree_le=maintenant,
    )  # fmt: skip
    db.add(message)
    await db.flush()
    await toucher(db, forum.id, maintenant)
    if (
        parent is not None
        and parent.auteur_id is not None
        and parent.auteur_id != utilisateur.id
        and await acces.est_du_club(db, parent.auteur_id, forum.club_id)
    ):
        notifier(
            db, parent.auteur_id, "forum_reponse", f"Réponse à ton message : {forum.titre}"[:200], None, lien(forum)
        )
    resultat = (await _vues(db, utilisateur, [message]))[0]
    await db.commit()
    return resultat, True


async def toucher(db: AsyncSession, forum_id: UUID, instant: datetime) -> None:
    """La date du dernier message, sans faire monter la version du forum (elle protège ses champs)."""
    await db.execute(
        update(Forum)
        .where(Forum.id == forum_id)
        .values(dernier_message_le=instant, modifie_le=Forum.modifie_le)
        .execution_options(synchronize_session=False)
    )


async def retirer(db: AsyncSession, utilisateur: Utilisateur, message_id: UUID) -> None:
    """L'auteur retire son message : le texte reste en base pour l'équipe, plus personne d'autre ne le lit."""
    message = await db.get(ForumMessage, message_id)
    if message is None or message.auteur_id != utilisateur.id:
        raise Introuvable
    await acces.forum_prive(db, utilisateur, message.forum_id)
    message = await db.get(ForumMessage, message_id, with_for_update=True, populate_existing=True)
    assert message is not None
    if message.etat is EtatMessage.retire:
        raise Refus("Ce message est déjà retiré.", 409)
    signale = await db.scalar(
        select(ForumSignalement.id)
        .where(ForumSignalement.message_id == message.id, ForumSignalement.etat == EtatSignalement.en_attente)
        .limit(1)
    )
    if message.etat is EtatMessage.masque or signale is not None:
        raise Refus("Ce message est signalé : attends la décision avant de le retirer.", 409)
    message.etat = EtatMessage.retire
    message.retire_le = datetime.now(UTC)
    message.retire_par = utilisateur.id
    await db.commit()
