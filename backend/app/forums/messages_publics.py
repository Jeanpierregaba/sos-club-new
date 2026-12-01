"""Messages d'un forum public (spec 058) : des contenus du moteur de modération. Rien ne se lit avant l'approbation de
l'équipe, sauf par l'auteur."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.articles.schemas import Signature
from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.forums import acces, vues
from app.forums.contact import refuser_les_coordonnees
from app.forums.models import EtatMessage, EtatSignalement, Forum, ForumSignalement
from app.forums.schemas import ChampsMessage, MessageEntree, MessageForum, MessagePublicAuteur, PageMessages
from app.forums.vues import MESSAGE_FORUM as TYPE
from app.moderation import service as moteur
from app.moderation.models import Contenu, DecisionModeration, EtatContenu, VersionContenu

PAR_JOUR = 20
PAR_PAGE = 50
DELAI_DOUBLON = timedelta(minutes=1)
INDISPONIBLE = "Le message auquel tu réponds n'est plus disponible."


async def _parent(db: AsyncSession, forum: Forum, reponse_a: UUID | None) -> UUID | None:
    if reponse_a is None:
        return None
    parent = await db.get(Contenu, reponse_a)
    if parent is None or parent.parent_id != forum.contenu_id or parent.version_publiee_id is None:
        raise Refus(INDISPONIBLE, 409)
    version = await db.get(VersionContenu, parent.version_publiee_id)
    # Un seul niveau : répondre à une réponse, c'est répondre au message d'origine.
    origine = version.donnees.get("reponse_a") if version else None
    return UUID(origine) if origine else parent.id


async def envoyer(
    db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, entree: MessageEntree, ip: str
) -> tuple[MessagePublicAuteur, bool]:
    # Le forum puis l'auteur, comme une décision de modération : deux ordres contraires se bloqueraient l'un l'autre.
    await db.execute(
        select(Contenu.id)
        .where(Contenu.id == select(Forum.contenu_id).where(Forum.id == forum_id).scalar_subquery())
        .with_for_update(read=True, key_share=True)
    )
    await moteur.verrouiller_auteur(db, utilisateur)
    forum, droits = await acces.forum_public(db, utilisateur, forum_id)
    if droits.raison is not None:
        raise Refus(droits.raison, 403)
    refuser_les_coordonnees(entree.texte)
    maintenant = datetime.now(UTC)
    origine = await _parent(db, forum, entree.reponse_a)
    doublon = await db.scalar(
        select(Contenu)
        .join(VersionContenu, VersionContenu.contenu_id == Contenu.id)
        .where(
            Contenu.auteur_id == utilisateur.id,
            Contenu.type == TYPE,
            Contenu.parent_id == forum.contenu_id,
            Contenu.etat != EtatContenu.retire,
            Contenu.cree_le > maintenant - DELAI_DOUBLON,
            VersionContenu.donnees["texte"].astext == entree.texte,
            VersionContenu.donnees["reponse_a"].astext.is_not_distinct_from(str(origine) if origine else None),
        )
        .limit(1)
    )
    if doublon is not None:
        return (await _miens(db, utilisateur, forum, doublon.id))[0], False
    debut = maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
    envoyes = await db.scalar(
        select(func.count()).where(Contenu.auteur_id == utilisateur.id, Contenu.type == TYPE, Contenu.cree_le >= debut)
    )
    if (envoyes or 0) >= PAR_JOUR:
        raise Refus(f"Tu as déjà envoyé {PAR_JOUR} messages aujourd'hui : réessaie demain.", 429)
    champs = ChampsMessage(texte=entree.texte, afficher_club=entree.afficher_club, reponse_a=origine)
    contenu = await moteur.creer(db, utilisateur, TYPE, champs.model_dump(mode="json"), parent_id=forum.contenu_id)
    await moteur.soumettre(db, contenu, utilisateur, ip)
    await db.flush()
    resultat = (await _miens(db, utilisateur, forum, contenu.id))[0]
    await db.commit()
    return resultat, True


async def _miens(
    db: AsyncSession, utilisateur: Utilisateur, forum: Forum, contenu_id: UUID | None = None
) -> list[MessagePublicAuteur]:
    motif = (
        select(DecisionModeration.motif)
        .where(DecisionModeration.contenu_id == Contenu.id)
        .order_by(DecisionModeration.decide_le.desc(), DecisionModeration.id.desc())
        .limit(1)
        .correlate(Contenu)
        .scalar_subquery()
    )
    requete = (
        select(Contenu, VersionContenu, motif)
        .join(VersionContenu, (VersionContenu.contenu_id == Contenu.id) & (VersionContenu.numero == 1))
        .where(Contenu.type == TYPE, Contenu.auteur_id == utilisateur.id, Contenu.parent_id == forum.contenu_id)
        .order_by(Contenu.cree_le.desc(), Contenu.id.desc())
        .limit(100)
    )
    if contenu_id is not None:
        requete = requete.where(Contenu.id == contenu_id)
    return [
        MessagePublicAuteur(
            id=contenu.id,
            texte=str(version.donnees["texte"]),
            etat=contenu.etat,
            motif=dernier if contenu.etat in (EtatContenu.refuse, EtatContenu.depublie) else None,
            cree_le=contenu.cree_le,
        )
        for contenu, version, dernier in (await db.execute(requete)).all()
    ]


async def mes_messages(db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID) -> list[MessagePublicAuteur]:
    """Les miens qui ne sont pas en ligne : en attente, refusés ou retirés du site."""
    forum, _ = await acces.forum_public(db, utilisateur, forum_id)
    return [
        m
        for m in await _miens(db, utilisateur, forum)
        if m.etat in (EtatContenu.en_attente, EtatContenu.refuse, EtatContenu.depublie)
    ]


async def retirer(db: AsyncSession, utilisateur: Utilisateur, contenu_id: UUID, ip: str) -> None:
    contenu = await moteur.contenu_de(db, utilisateur, contenu_id, TYPE, verrouiller=True)
    await moteur.retirer_definitivement(db, contenu, utilisateur, ip)
    # Plus rien à examiner.
    await db.execute(
        update(ForumSignalement)
        .where(ForumSignalement.contenu_id == contenu.id, ForumSignalement.etat == EtatSignalement.en_attente)
        .values(etat=EtatSignalement.confirme, decide_par=utilisateur.id, decide_le=datetime.now(UTC))
    )
    await db.commit()


async def lister(db: AsyncSession, utilisateur: Utilisateur | None, forum_id: UUID, page: int) -> PageMessages:
    forum, _ = await acces.forum_public(db, utilisateur, forum_id)
    filtre = (Contenu.type == TYPE, Contenu.parent_id == forum.contenu_id, Contenu.version_publiee_id.is_not(None))
    total = (await db.scalar(select(func.count()).select_from(Contenu).where(*filtre))) or 0
    lignes = (
        await db.execute(
            select(Contenu, VersionContenu)
            .join(VersionContenu, VersionContenu.id == Contenu.version_publiee_id)
            .where(*filtre)
            .order_by(Contenu.publie_le, Contenu.id)
            .offset((page - 1) * PAR_PAGE)
            .limit(PAR_PAGE)
        )
    ).all()
    auteurs = {c.auteur_id for c, _ in lignes}
    signatures = await vues.signatures(db, auteurs)
    clubs = await vues.clubs_des_eleves(db, auteurs)
    cibles = {UUID(v.donnees["reponse_a"]) for _, v in lignes if v.donnees.get("reponse_a")}
    parent = aliased(Contenu)
    # Une réponse à un message retiré depuis reste lisible, sans renvoi.
    lisibles = set(
        await db.scalars(select(parent.id).where(parent.id.in_(cibles), parent.version_publiee_id.is_not(None)))
    )
    signales: set[UUID | None] = set()
    if utilisateur is not None:
        signales = set(
            await db.scalars(
                select(ForumSignalement.contenu_id).where(
                    ForumSignalement.contenu_id.in_([c.id for c, _ in lignes]), ForumSignalement.par == utilisateur.id
                )
            )
        )
    messages = []
    for contenu, version in lignes:
        signature = signatures.get(contenu.auteur_id, vues.INCONNU)
        if signature.profil == "eleve" and version.donnees.get("afficher_club"):
            signature = Signature(profil="eleve", nom=signature.nom, club=clubs.get(contenu.auteur_id))
        cible = version.donnees.get("reponse_a")
        messages.append(
            MessageForum(
                id=contenu.id,
                texte=str(version.donnees["texte"]),
                etat=EtatMessage.visible,
                signature=signature,
                animateur=signature.profil == "encadreur",
                mien=utilisateur is not None and contenu.auteur_id == utilisateur.id,
                reponse_a=UUID(cible) if cible and UUID(cible) in lisibles else None,
                cree_le=contenu.publie_le or contenu.cree_le,
                signale=contenu.id in signales,
            )
        )
    return PageMessages(messages=messages, total=total, page=page, pages=max(1, -(-total // PAR_PAGE)))
