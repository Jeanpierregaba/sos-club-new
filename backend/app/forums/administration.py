"""Les forums vus par l'équipe (spec 058) : dans son périmètre, privés compris. Lire les messages d'un forum privé
s'inscrit au journal, sans leur texte."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.admin.models import JournalAudit
from app.clubs import activation
from app.clubs.models import Club
from app.comptes.inscription import Refus
from app.comptes.models import Role, Utilisateur
from app.eleves.models import Eleve
from app.forums import acces as droits
from app.forums import animation, vues
from app.forums.models import (
    EtatForum,
    EtatMessage,
    EtatSignalement,
    Forum,
    ForumMessage,
    ForumSignalement,
    VisibiliteForum,
)
from app.forums.schemas import (
    ForumAdmin,
    ForumAdminDetail,
    MessageAdmin,
    PageForumsAdmin,
    PageMessagesAdmin,
    RetraitEquipeEntree,
    SignalementForumAdmin,
)
from app.forums.vues import MESSAGE_FORUM
from app.moderation.models import Contenu, EtatContenu, VersionContenu
from app.moderation.service import Introuvable
from app.notifications.service import notifier
from app.referentiel.models import Etablissement, Iesg

PAR_PAGE = 20
MESSAGES_PAR_PAGE = 50
LIMITE_SIGNALEMENTS = 200
DELAI_LECTURE = timedelta(minutes=15)


def _requete(acces: Acces) -> Select[tuple[Forum, str]]:
    """Les forums du périmètre. Le brouillon d'un forum public reste le travail privé de son auteur."""
    requete = (
        select(Forum, Iesg.dre_code)
        .join(Club, Club.id == Forum.club_id)
        .join(Etablissement, Etablissement.id == Club.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .outerjoin(Contenu, Contenu.id == Forum.contenu_id)
        .where(or_(Forum.contenu_id.is_(None), Contenu.etat != EtatContenu.brouillon, Contenu.publie_le.is_not(None)))
    )
    if not acces.national:
        requete = requete.where(Iesg.dre_code == acces.collaborateur.perimetre_dre)
    return requete


async def _forum(db: AsyncSession, acces: Acces, forum_id: UUID) -> tuple[Forum, str]:
    ligne = (await db.execute(_requete(acces).where(Forum.id == forum_id))).one_or_none()
    if ligne is None:
        raise Introuvable
    return ligne[0], ligne[1]


async def _presenter(db: AsyncSession, lignes: list[tuple[Forum, str]]) -> list[ForumAdmin]:
    forums = [f for f, _ in lignes]
    dres = {f.id: dre for f, dre in lignes}
    signales = {
        i: n
        for i, n in await db.execute(
            select(ForumSignalement.forum_id, func.count())
            .where(
                ForumSignalement.forum_id.in_([f.id for f in forums]),
                ForumSignalement.etat == EtatSignalement.en_attente,
            )
            .group_by(ForumSignalement.forum_id)
        )
    }
    publies = set(
        await db.scalars(
            select(Contenu.id).where(
                Contenu.id.in_([f.contenu_id for f in forums if f.contenu_id]), Contenu.version_publiee_id.is_not(None)
            )
        )
    )
    return [
        ForumAdmin(
            **resume.model_dump(),
            dre_code=dres[forum.id],
            en_ligne=forum.etat is not EtatForum.retire and (forum.contenu_id is None or forum.contenu_id in publies),
            signalements=signales.get(forum.id, 0),
        )
        for forum, resume in zip(forums, await vues.resumes(db, forums, publie=False), strict=True)
    ]


async def lister(
    db: AsyncSession, acces: Acces, *, visibilite: VisibiliteForum | None, recherche: str | None, page: int
) -> PageForumsAdmin:
    requete = _requete(acces)
    if visibilite is not None:
        requete = requete.where(Forum.visibilite == visibilite)
    if recherche and recherche.strip():
        requete = requete.where(Club.nom.icontains(recherche.strip(), autoescape=True))
    total = (await db.scalar(select(func.count()).select_from(requete.with_only_columns(Forum.id).subquery()))) or 0
    lignes = (
        await db.execute(
            requete.order_by(func.coalesce(Forum.dernier_message_le, Forum.cree_le).desc(), Forum.id)
            .offset((page - 1) * PAR_PAGE)
            .limit(PAR_PAGE)
        )
    ).all()
    return PageForumsAdmin(
        forums=await _presenter(db, [(f, d) for f, d in lignes]),
        total=total,
        page=page,
        pages=max(1, -(-total // PAR_PAGE)),
        signalements_en_attente=await compter_signalements(db, acces),
    )


async def _journaliser_lecture(
    db: AsyncSession, acces: Acces, forum: Forum, dre: str | None, vue: str, ip: str
) -> None:
    """Ouvrir un forum privé s'inscrit au journal, sans aucun texte. La page se recharge après chaque décision : une même
    vue n'est inscrite qu'une fois par quart d'heure, sinon les lectures se perdraient dans le bruit."""
    if forum.contenu_id is not None:
        return
    deja = await db.scalar(
        select(JournalAudit.id)
        .where(
            JournalAudit.action == "forum_prive_consulte",
            JournalAudit.auteur_id == acces.utilisateur.id,
            JournalAudit.cible_id == str(forum.id),
            JournalAudit.details["vue"].astext == vue,
            JournalAudit.quand > datetime.now(UTC) - DELAI_LECTURE,
        )
        .limit(1)
    )
    if deja is None:
        journaliser(
            db, "forum_prive_consulte", acces.utilisateur, cible_type="forum", cible_id=forum.id, perimetre=dre,
            details={"vue": vue}, adresse_ip=ip,
        )  # fmt: skip


async def detail(db: AsyncSession, acces: Acces, forum_id: UUID, ip: str) -> ForumAdminDetail:
    forum, dre = await _forum(db, acces, forum_id)
    await _journaliser_lecture(db, acces, forum, dre, "forum", ip)
    [resume] = await _presenter(db, [(forum, dre)])
    presentation = (await vues.sujets(db, [forum], publie=False)).get(forum.id, ("", "", ""))[2]
    resultat = ForumAdminDetail(
        **resume.model_dump(),
        presentation=presentation,
        motif=forum.motif,
        contenu_id=forum.contenu_id,
        exclusions=await animation.exclusions(db, forum),
    )
    await db.commit()
    return resultat


async def _noms(db: AsyncSession, ids: set[UUID]) -> dict[UUID, tuple[str, str]]:
    """Le pseudonyme d'un élève, le nom d'un encadreur : la fiche d'inscrit dit le reste à qui en a le droit."""
    if not ids:
        return {}
    lignes = await db.execute(
        select(Utilisateur, Eleve.pseudonyme)
        .outerjoin(Eleve, Eleve.utilisateur_id == Utilisateur.id)
        .where(Utilisateur.id.in_(ids))
    )
    return {
        u.id: (pseudonyme or "Un élève" if u.role is Role.eleve else f"{u.prenom} {u.nom}".strip(), u.role.value)
        for u, pseudonyme in lignes.all()
    }


async def messages(db: AsyncSession, acces: Acces, forum_id: UUID, page: int, ip: str) -> PageMessagesAdmin:
    forum, dre = await _forum(db, acces, forum_id)
    debut = (page - 1) * MESSAGES_PAR_PAGE
    lignes: list[tuple[UUID, str, EtatMessage, UUID | None, datetime, str | None]]
    if forum.contenu_id is None:
        total = (await db.scalar(select(func.count()).where(ForumMessage.forum_id == forum.id))) or 0
        lignes = [
            (m.id, m.texte, m.etat, m.auteur_id, m.cree_le, m.motif)
            for m in (
                await db.scalars(
                    select(ForumMessage)
                    .where(ForumMessage.forum_id == forum.id)
                    .order_by(ForumMessage.id)
                    .offset(debut)
                    .limit(MESSAGES_PAR_PAGE)
                )
            ).all()
        ]
        journaliser(
            db, "forum_prive_consulte", acces.utilisateur, cible_type="forum", cible_id=forum.id, perimetre=dre,
            details={"vue": "messages", "page": page}, adresse_ip=ip,
        )  # fmt: skip
    else:
        filtre = (
            Contenu.type == MESSAGE_FORUM,
            Contenu.parent_id == forum.contenu_id,
            Contenu.version_publiee_id.is_not(None),
        )
        total = (await db.scalar(select(func.count()).select_from(Contenu).where(*filtre))) or 0
        lignes = [
            (c.id, str(v.donnees["texte"]), EtatMessage.visible, c.auteur_id, c.publie_le or c.cree_le, None)
            for c, v in (
                await db.execute(
                    select(Contenu, VersionContenu)
                    .join(VersionContenu, VersionContenu.id == Contenu.version_publiee_id)
                    .where(*filtre)
                    .order_by(Contenu.publie_le, Contenu.id)
                    .offset(debut)
                    .limit(MESSAGES_PAR_PAGE)
                )
            ).all()
        ]
    noms = await _noms(db, {ligne[3] for ligne in lignes if ligne[3]})
    cible = ForumSignalement.message_id if forum.contenu_id is None else ForumSignalement.contenu_id
    signales = {
        i: n
        for i, n in await db.execute(
            select(cible, func.count())
            .where(cible.in_([ligne[0] for ligne in lignes]), ForumSignalement.etat == EtatSignalement.en_attente)
            .group_by(cible)
        )
    }
    resultat = PageMessagesAdmin(
        messages=[
            MessageAdmin(
                id=identifiant,
                texte=texte,
                etat=etat,
                auteur=noms[auteur][0] if auteur in noms else "Compte fermé",
                role=noms[auteur][1] if auteur in noms else None,
                utilisateur_id=auteur,
                cree_le=cree_le,
                motif=motif,
                signalements=signales.get(identifiant, 0),
            )
            for identifiant, texte, etat, auteur, cree_le, motif in lignes
        ],
        total=total,
        page=page,
        pages=max(1, -(-total // MESSAGES_PAR_PAGE)),
    )
    await db.commit()
    return resultat


# Signalements ------------------------------------------------------------------------------------------------------


def _signalements(acces: Acces) -> Select[Any]:
    requete = (
        select(ForumSignalement, Forum)
        .join(Forum, Forum.id == ForumSignalement.forum_id)
        .join(Club, Club.id == Forum.club_id)
        .join(Etablissement, Etablissement.id == Club.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .where(ForumSignalement.etat == EtatSignalement.en_attente)
    )
    if not acces.national:
        requete = requete.where(Iesg.dre_code == acces.collaborateur.perimetre_dre)
    return requete


async def compter_signalements(db: AsyncSession, acces: Acces) -> int:
    """Le nombre de messages signalés en attente, pas de signalements."""
    cible = func.coalesce(ForumSignalement.message_id, ForumSignalement.contenu_id)
    return (await db.scalar(_signalements(acces).with_only_columns(func.count(cible.distinct())))) or 0


async def signalements(db: AsyncSession, acces: Acces, ip: str) -> list[SignalementForumAdmin]:
    lignes = (
        await db.execute(_signalements(acces).order_by(ForumSignalement.cree_le).limit(LIMITE_SIGNALEMENTS))
    ).all()
    messages_ = {
        m.id: m
        for m in (
            await db.scalars(select(ForumMessage).where(ForumMessage.id.in_([s.message_id for s, _ in lignes])))
        ).all()
    }
    contenus = {
        c.id: (c, v)
        for c, v in (
            await db.execute(
                select(Contenu, VersionContenu)
                .join(VersionContenu, VersionContenu.contenu_id == Contenu.id)
                .where(Contenu.id.in_([s.contenu_id for s, _ in lignes]), VersionContenu.numero == 1)
            )
        ).all()
    }
    noms = await _noms(
        db, {m.auteur_id for m in messages_.values() if m.auteur_id} | {c.auteur_id for c, _ in contenus.values()}
    )
    forums = {f.id: f for _, f in lignes}
    titres = await vues.sujets(db, list(forums.values()), publie=False)
    # Le texte des messages signalés se lit ici : pour un forum privé, c'est une lecture comme une autre.
    for prive in forums.values():
        dre = await activation.dre_du_club(db, prive.club_id)
        await _journaliser_lecture(db, acces, prive, dre, "signalements", ip)
    groupes: dict[UUID, SignalementForumAdmin] = {}
    for s, forum in lignes:
        cible_id = s.message_id or s.contenu_id
        if cible_id in groupes:
            groupes[cible_id].motifs.append(s.motif)
            groupes[cible_id].nombre += 1
            continue
        if s.message_id is not None:
            message = messages_[s.message_id]
            texte, auteur_id = message.texte, message.auteur_id
            masque = message.etat is EtatMessage.masque
        else:
            contenu, version = contenus[s.contenu_id]
            texte, auteur_id = str(version.donnees["texte"]), contenu.auteur_id
            masque = False
        nom, role = noms.get(auteur_id, ("Compte fermé", None)) if auteur_id else ("Compte fermé", None)
        groupes[cible_id] = SignalementForumAdmin(
            cible="message" if s.message_id is not None else "contenu",
            cible_id=cible_id,
            forum_id=forum.id,
            forum=titres.get(forum.id, ("", "", ""))[0],
            visibilite=forum.visibilite,
            texte=texte,
            auteur=nom,
            role=role,
            masque=masque,
            motifs=[s.motif],
            nombre=1,
            signale_le=s.cree_le,
        )
    await db.commit()
    return list(groupes.values())


async def _message(db: AsyncSession, acces: Acces, message_id: UUID) -> tuple[ForumMessage, Forum]:
    message = await db.get(ForumMessage, message_id)
    if message is None:
        raise Introuvable
    forum, _ = await _forum(db, acces, message.forum_id)
    message = await db.get(ForumMessage, message_id, with_for_update=True, populate_existing=True)
    assert message is not None
    return message, forum


async def retirer_message(
    db: AsyncSession, acces: Acces, message_id: UUID, entree: RetraitEquipeEntree, ip: str
) -> None:
    message, forum = await _message(db, acces, message_id)
    await animation.retirer_message(
        db, message, forum, acces.utilisateur, "equipe", entree.motif, EtatMessage(entree.etat), ip
    )
    await db.commit()


async def classer(db: AsyncSession, acces: Acces, cible_id: UUID, ip: str) -> None:
    """Rien à reprocher au message : un privé masqué est rétabli, un public reste en ligne."""
    if await db.get(ForumMessage, cible_id) is not None:
        message, forum = await _message(db, acces, cible_id)
        await animation.retablir_message(db, message, forum, acces.utilisateur, "equipe", ip)
        await db.commit()
        return
    contenu = await db.get(Contenu, cible_id)
    forum_id = (
        await db.scalar(select(Forum.id).where(Forum.contenu_id == contenu.parent_id))
        if contenu is not None and contenu.type == MESSAGE_FORUM
        else None
    )
    if forum_id is None:
        raise Introuvable
    _, perimetre = await _forum(db, acces, forum_id)
    clos = await db.execute(
        update(ForumSignalement)
        .where(ForumSignalement.contenu_id == cible_id, ForumSignalement.etat == EtatSignalement.en_attente)
        .values(etat=EtatSignalement.rejete, decide_par=acces.utilisateur.id, decide_le=datetime.now(UTC))
    )
    if not clos.rowcount:  # type: ignore[attr-defined]
        raise Refus(animation.DEJA_DECIDE, 409)
    journaliser(
        db, "forum_signalement_classe", acces.utilisateur, cible_type="forum", cible_id=forum_id, perimetre=perimetre,
        details={"message_id": str(cible_id)}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()


# Le forum lui-même ------------------------------------------------------------------------------------------------


async def changer_etat(
    db: AsyncSession, acces: Acces, forum_id: UUID, etat: EtatForum, motif: str | None, ip: str
) -> ForumAdminDetail:
    forum, dre = await _forum(db, acces, forum_id)
    forum = await db.get_one(Forum, forum_id, with_for_update=droits.VERROU, populate_existing=True)
    # Un forum clos par un encadreur se clôt encore par l'équipe : elle seule pourra alors le rouvrir.
    if forum.etat is etat and not (etat is EtatForum.clos and forum.motif is None):
        raise Refus("Ce forum est déjà dans cet état.", 409)
    if etat is EtatForum.retire and forum.contenu_id is not None:
        raise Refus("Un forum public se retire du site depuis la file de modération.", 409)
    forum.etat = etat
    # Le motif de l'équipe réserve la réouverture à l'équipe.
    forum.motif = motif if etat is not EtatForum.ouvert else None
    titres = {
        EtatForum.ouvert: "Ton forum est rouvert",
        EtatForum.clos: "Ton forum est clos par l'équipe",
        EtatForum.retire: "Ton forum est retiré par l'équipe",
    }
    if forum.cree_par is not None and await droits.est_du_club(db, forum.cree_par, forum.club_id):
        notifier(db, forum.cree_par, "forum_equipe", titres[etat], motif, "/mes-forums")
    details = {"par": "equipe"}
    if etat is EtatForum.ouvert:
        journaliser(
            db, "forum_rouvert", acces.utilisateur, cible_type="forum", cible_id=forum.id, perimetre=dre,
            details=details, adresse_ip=ip,
        )  # fmt: skip
    elif etat is EtatForum.clos:
        journaliser(
            db, "forum_clos", acces.utilisateur, cible_type="forum", cible_id=forum.id, perimetre=dre, details=details,
            adresse_ip=ip,
        )  # fmt: skip
    else:
        journaliser(
            db, "forum_prive_retire", acces.utilisateur, cible_type="forum", cible_id=forum.id, perimetre=dre,
            details=details, adresse_ip=ip,
        )  # fmt: skip
    await db.commit()
    return await detail(db, acces, forum_id, ip)


async def exclure(db: AsyncSession, acces: Acces, forum_id: UUID, message_id: UUID, motif: str, ip: str) -> None:
    forum, _ = await _forum(db, acces, forum_id)
    await animation.exclure_du_forum(db, forum, message_id, acces.utilisateur, "equipe", motif, ip)
    await db.commit()


async def readmettre(db: AsyncSession, acces: Acces, forum_id: UUID, exclusion_id: UUID, ip: str) -> None:
    forum, _ = await _forum(db, acces, forum_id)
    await animation.lever_par_l_equipe(db, forum, exclusion_id, acces.utilisateur, ip)
    await db.commit()
