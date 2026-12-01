"""Forums d'un club (spec 058) : création et vie d'un forum, par les encadreurs du club."""

from collections.abc import Sequence
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.journal import journaliser
from app.clubs import activation
from app.clubs.models import CLUB_VIVANT, Adhesion, Club, EtatAdhesion
from app.clubs.mon_club_sante import club_de_l_encadreur
from app.clubs.requetes import encadreurs_actifs
from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.forums import acces, vues
from app.forums.contact import refuser_les_coordonnees
from app.forums.models import EtatForum, EtatSignalement, Forum, ForumSignalement, VisibiliteForum
from app.forums.schemas import (
    ChampsForum,
    CreationForum,
    DroitsForum,
    ForumAnime,
    ForumDetail,
    MesForums,
    ModificationForum,
    PageForums,
)
from app.moderation import service as moteur
from app.moderation.models import Contenu, DecisionModeration, EtatContenu
from app.moderation.service import Introuvable
from app.notifications.service import notifier
from app.referentiel.models import Axe

TYPE = "forum"
MAX_PRIVES_OUVERTS = 10
PAR_PAGE = 20
VERSION = "Ce forum a été modifié entre-temps : recharge la page."
CLUB_INACTIF = "Ton club n'est pas en service : il n'ouvre pas de forum pour l'instant."


def lien_prive(forum_id: UUID) -> str:
    return f"/mon-club/forums/{forum_id}"


def lien_public(forum_id: UUID) -> str:
    return f"/forums/{forum_id}"


def lien(forum: Forum) -> str:
    return lien_prive(forum.id) if forum.visibilite is VisibiliteForum.prive else lien_public(forum.id)


async def verifier_axe(db: AsyncSession, code: str, actuel: str | None = None) -> None:
    if code == actuel:
        return
    axe = await db.get(Axe, code)
    if axe is None or not axe.actif:
        raise Refus("Cet axe n'existe pas ou n'est plus proposé : choisis-en un autre.", 422)


async def du_club(db: AsyncSession, club_id: UUID, *, sauf: UUID | None = None) -> list[UUID]:
    """Les membres confirmés, le président et les encadreurs du club : ceux à qui un forum du club s'annonce."""
    ids = list((await db.scalars(activation.eleves_comptes(club_id))).all())
    ids += list((await db.scalars(encadreurs_actifs(club_id))).all())
    anciens = set(
        await db.scalars(
            select(Utilisateur.id).where(Utilisateur.id.in_(ids), Utilisateur.ancien_eleve_le.is_not(None))
        )
    )
    return [i for i in dict.fromkeys(ids) if i != sauf and i not in anciens]


# Création et modification ---------------------------------------------------------------------------------------


async def creer(db: AsyncSession, utilisateur: Utilisateur, entree: CreationForum, ip: str) -> ForumAnime:
    refuser_les_coordonnees(entree.titre, entree.presentation)
    # Sous le verrou du club : le plafond des forums ouverts se compte sans course, et une suspension attend.
    club = await club_de_l_encadreur(db, utilisateur, verrouiller=True)
    if not activation.est_en_service(club):
        raise Refus(CLUB_INACTIF, 403)
    await verifier_axe(db, entree.axe_code)
    champs = ChampsForum(titre=entree.titre, axe_code=entree.axe_code, presentation=entree.presentation)
    forum = Forum(id=uuid7(), club_id=club.id, cree_par=utilisateur.id, visibilite=entree.visibilite)
    if entree.visibilite is VisibiliteForum.prive:
        ouverts = await db.scalar(
            select(func.count())
            .select_from(Forum)
            .where(Forum.club_id == club.id, Forum.visibilite == VisibiliteForum.prive, Forum.etat == EtatForum.ouvert)
        )
        if (ouverts or 0) >= MAX_PRIVES_OUVERTS:
            raise Refus(
                f"Ton club a déjà {MAX_PRIVES_OUVERTS} forums privés ouverts : clos-en un avant d'en créer un autre.",
                409,
            )
        forum.titre, forum.axe_code, forum.presentation = champs.titre, champs.axe_code, champs.presentation
    else:
        contenu = await moteur.creer(db, utilisateur, TYPE, champs.model_dump(mode="json"), club_id=club.id)
        forum.contenu_id = contenu.id
    db.add(forum)
    await db.flush()
    if forum.visibilite is VisibiliteForum.prive:
        for destinataire in await du_club(db, club.id, sauf=utilisateur.id):
            notifier(
                db, destinataire, "forum_ouvert", f"Nouveau forum de ton club : {champs.titre}"[:200],
                "Un forum privé, réservé aux membres de ton club.", lien(forum),
            )  # fmt: skip
    journaliser(
        db, "forum_cree", utilisateur, cible_type="forum", cible_id=forum.id,
        perimetre=await activation.dre_du_club(db, club.id), details={"visibilite": forum.visibilite.value},
        adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await anime(db, utilisateur, forum.id)


def _verifier_version(forum: Forum, contenu: Contenu | None, version: int) -> None:
    if (contenu.version if contenu is not None else forum.version) != version:
        raise Refus(VERSION, 409)


async def _de_l_animateur(
    db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, version: int
) -> tuple[Forum, Contenu | None]:
    """Le forum verrouillé, version contrôlée. Un public se rédige par son auteur seul."""
    forum = await acces.forum_anime(db, utilisateur, forum_id)
    contenu = None
    if forum.contenu_id is None:
        forum = await acces.forum_anime(db, utilisateur, forum_id, verrouiller=True)
    else:
        # Le contenu seul, comme une décision de modération : verrouiller aussi le forum inverserait l'ordre des verrous.
        contenu = await moteur.contenu_de(db, utilisateur, forum.contenu_id, TYPE, verrouiller=True)
    _verifier_version(forum, contenu, version)
    return forum, contenu


async def modifier(
    db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, entree: ModificationForum, ip: str
) -> ForumAnime:
    refuser_les_coordonnees(entree.titre, entree.presentation)
    forum, contenu = await _de_l_animateur(db, utilisateur, forum_id, entree.version)
    champs = ChampsForum(titre=entree.titre, axe_code=entree.axe_code, presentation=entree.presentation)
    if contenu is None:
        # Lecture seule : ni un forum clos par l'équipe, ni celui d'un club à l'arrêt ne se réécrit.
        if forum.motif is not None:
            raise Refus("L'équipe nationale a clos ce forum : il ne se modifie plus.", 403)
        club = await db.get(Club, forum.club_id)
        if club is None or not activation.est_en_service(club):
            raise Refus(CLUB_INACTIF, 403)
        await verifier_axe(db, champs.axe_code, forum.axe_code)
        journaliser(
            db, "forum_modifie", utilisateur, cible_type="forum", cible_id=forum.id,
            perimetre=await activation.dre_du_club(db, forum.club_id), details={}, adresse_ip=ip,
        )  # fmt: skip
        forum.titre, forum.axe_code, forum.presentation = champs.titre, champs.axe_code, champs.presentation
    else:
        actuels = (await moteur.version_visible_auteur(db, contenu)).donnees
        await verifier_axe(db, champs.axe_code, actuels.get("axe_code"))
        await moteur.modifier(db, contenu, champs.model_dump(mode="json"))
    await db.commit()
    return await anime(db, utilisateur, forum_id)


async def _public_de_l_auteur(
    db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, version: int
) -> tuple[Forum, Contenu]:
    forum, contenu = await _de_l_animateur(db, utilisateur, forum_id, version)
    if contenu is None:
        raise Refus("Un forum privé ne passe pas par l'équipe : il est déjà ouvert à ton club.", 409)
    return forum, contenu


async def soumettre(db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, version: int, ip: str) -> ForumAnime:
    forum, contenu = await _public_de_l_auteur(db, utilisateur, forum_id, version)
    club = await db.get(Club, forum.club_id)
    if club is None or not activation.est_en_service(club):
        raise Refus(CLUB_INACTIF, 403)
    await moteur.soumettre(db, contenu, utilisateur, ip)
    await db.commit()
    return await anime(db, utilisateur, forum_id)


async def reprendre(db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, version: int, ip: str) -> ForumAnime:
    _, contenu = await _public_de_l_auteur(db, utilisateur, forum_id, version)
    await moteur.retirer(db, contenu, utilisateur, ip)
    await db.commit()
    return await anime(db, utilisateur, forum_id)


async def supprimer(db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, version: int) -> None:
    """Seul un public jamais soumis se supprime ; un privé se clôt."""
    forum, contenu = await _public_de_l_auteur(db, utilisateur, forum_id, version)
    if not await moteur.jamais_soumis(db, contenu):
        raise Refus("Seul un brouillon jamais soumis peut être supprimé.", 409)
    await db.delete(forum)
    await db.flush()
    await moteur.supprimer(db, contenu)
    await db.commit()


async def changer_etat(
    db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, etat: EtatForum, ip: str
) -> ForumAnime:
    forum = await acces.forum_anime(db, utilisateur, forum_id, verrouiller=True)
    # Un forum public se clôt une fois en ligne : le brouillon d'un collègue n'existe pas pour les autres.
    contenu = await db.get(Contenu, forum.contenu_id) if forum.contenu_id else None
    if not _visible_de(utilisateur, forum, contenu):
        raise Introuvable
    if contenu is not None and contenu.version_publiee_id is None:
        raise Refus("Ce forum n'est pas en ligne.", 409)
    if forum.etat is etat:
        raise Refus("Ce forum est déjà dans cet état.", 409)
    if etat is EtatForum.ouvert:
        if forum.motif is not None:
            raise Refus("L'équipe nationale a clos ce forum : elle seule peut le rouvrir.", 403)
        club = await db.get(Club, forum.club_id, with_for_update=True, populate_existing=True)
        if club is None or not activation.est_en_service(club):
            raise Refus(CLUB_INACTIF, 403)
        if forum.visibilite is VisibiliteForum.prive:
            ouverts = await db.scalar(
                select(func.count())
                .select_from(Forum)
                .where(
                    Forum.club_id == club.id, Forum.visibilite == VisibiliteForum.prive, Forum.etat == EtatForum.ouvert
                )
            )
            if (ouverts or 0) >= MAX_PRIVES_OUVERTS:
                raise Refus(f"Ton club a déjà {MAX_PRIVES_OUVERTS} forums privés ouverts.", 409)
    forum.etat = etat
    journaliser(
        db, "forum_rouvert" if etat is EtatForum.ouvert else "forum_clos", utilisateur, cible_type="forum",
        cible_id=forum.id, perimetre=await activation.dre_du_club(db, forum.club_id), details={"par": "encadreur"},
        adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await anime(db, utilisateur, forum_id)


# Lecture par les encadreurs -------------------------------------------------------------------------------------


async def _animes(db: AsyncSession, utilisateur: Utilisateur, forums: Sequence[Forum]) -> list[ForumAnime]:
    ids = [f.id for f in forums]
    contenus = {
        c.id: c
        for c in (
            await db.scalars(select(Contenu).where(Contenu.id.in_([f.contenu_id for f in forums if f.contenu_id])))
        ).all()
    }
    motifs: dict[UUID, str | None] = {}
    for contenu_id, motif in await db.execute(
        select(DecisionModeration.contenu_id, DecisionModeration.motif)
        .where(DecisionModeration.contenu_id.in_(contenus))
        .order_by(DecisionModeration.decide_le, DecisionModeration.id)
    ):
        motifs[contenu_id] = motif
    signales = {
        i: n
        for i, n in await db.execute(
            select(ForumSignalement.forum_id, func.count(ForumSignalement.message_id.distinct()))
            .where(
                ForumSignalement.forum_id.in_(ids),
                ForumSignalement.etat == EtatSignalement.en_attente,
                ForumSignalement.message_id.is_not(None),
            )
            .group_by(ForumSignalement.forum_id)
        )
    }
    textes = await vues.sujets(db, forums, pour=utilisateur.id)
    resultat = []
    for forum, resume in zip(forums, await vues.resumes(db, forums, pour=utilisateur.id), strict=True):
        contenu = contenus.get(forum.contenu_id) if forum.contenu_id else None
        mien = contenu is None or contenu.auteur_id == utilisateur.id
        refuse = contenu is not None and contenu.etat in (
            EtatContenu.refuse, EtatContenu.a_corriger, EtatContenu.depublie,
        )  # fmt: skip
        donnees: dict[str, Any] = resume.model_dump()
        resultat.append(
            ForumAnime(
                **donnees,
                etat_contenu=contenu.etat if contenu else None,
                motif_decision=motifs.get(contenu.id) if contenu is not None and refuse else forum.motif,
                version=contenu.version if contenu else forum.version,
                presentation=textes.get(forum.id, ("", "", ""))[2],
                mien=mien,
                modifiable=mien and (contenu is None or contenu.etat in moteur.MODIFIABLES),
                soumettable=mien and contenu is not None and contenu.etat in moteur.SOUMETTABLES,
                retirable=mien and contenu is not None and contenu.etat is EtatContenu.en_attente,
                supprimable=mien and contenu is not None and await moteur.jamais_soumis(db, contenu),
                en_ligne=forum.visibilite is VisibiliteForum.prive
                or (contenu is not None and contenu.version_publiee_id is not None),
                signalements=signales.get(forum.id, 0),
            )
        )
    return resultat


def _visible_de(utilisateur: Utilisateur, forum: Forum, contenu: Contenu | None) -> bool:
    """Le brouillon d'un collègue reste privé tant qu'il ne l'a pas soumis."""
    return (
        contenu is None
        or contenu.auteur_id == utilisateur.id
        or contenu.etat is not EtatContenu.brouillon
        or contenu.publie_le is not None
    )


async def anime(db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID) -> ForumAnime:
    forum = await acces.forum_anime(db, utilisateur, forum_id)
    contenu = await db.get(Contenu, forum.contenu_id) if forum.contenu_id else None
    if not _visible_de(utilisateur, forum, contenu):
        raise Introuvable
    await db.refresh(forum)
    return (await _animes(db, utilisateur, [forum]))[0]


async def mes_forums(db: AsyncSession, utilisateur: Utilisateur) -> MesForums:
    club = await club_de_l_encadreur(db, utilisateur)
    lignes = await db.execute(
        select(Forum, Contenu)
        .outerjoin(Contenu, Contenu.id == Forum.contenu_id)
        .where(Forum.club_id == club.id, Forum.etat != EtatForum.retire)
        .order_by(Forum.modifie_le.desc(), Forum.id.desc())
        .limit(200)
    )
    forums = [f for f, c in lignes.all() if _visible_de(utilisateur, f, c)]
    en_service = activation.est_en_service(club)
    return MesForums(
        forums=await _animes(db, utilisateur, forums),
        club=club.nom,
        peut_creer=en_service,
        raison=None if en_service else CLUB_INACTIF,
    )


# Lecture par les membres et le public ----------------------------------------------------------------------------


async def detail(db: AsyncSession, forum: Forum, droits: acces.Droits) -> ForumDetail:
    [resume] = await vues.resumes(db, [forum])
    presentation = (await vues.sujets(db, [forum])).get(forum.id, ("", "", ""))[2]
    return ForumDetail(
        **resume.model_dump(),
        presentation=presentation,
        droits=DroitsForum(ecrire=droits.ecrire, signaler=droits.signaler, animer=droits.animer, raison=droits.raison),
    )


async def _club_de(db: AsyncSession, utilisateur: Utilisateur) -> UUID:
    """Le club dont cette personne lit les forums privés ; sinon `Introuvable`."""
    try:
        return (await club_de_l_encadreur(db, utilisateur)).id
    except Refus:
        pass
    club_id = await db.scalar(
        select(Club.id)
        .outerjoin(Adhesion, (Adhesion.club_id == Club.id) & (Adhesion.etat == EtatAdhesion.active))
        .where(
            Club.etat.in_(CLUB_VIVANT),
            (Adhesion.eleve_id == utilisateur.id) | (Club.president_id == utilisateur.id),
        )
        # Président d'abord : la liste ne change pas d'un appel à l'autre.
        .order_by((Club.president_id == utilisateur.id).desc(), Club.id)
        .limit(1)
    )
    if club_id is None or not await acces.est_membre_du_club(db, utilisateur, club_id):
        raise Introuvable
    return club_id


async def _page(db: AsyncSession, requete: Any, page: int) -> PageForums:
    total = (await db.scalar(select(func.count()).select_from(requete.order_by(None).subquery()))) or 0
    forums = list((await db.scalars(requete.offset((page - 1) * PAR_PAGE).limit(PAR_PAGE))).all())
    return PageForums(
        forums=await vues.resumes(db, forums), total=total, page=page, pages=max(1, -(-total // PAR_PAGE))
    )


async def forums_du_club(db: AsyncSession, utilisateur: Utilisateur, page: int) -> PageForums:
    club_id = await _club_de(db, utilisateur)
    return await _page(
        db,
        select(Forum)
        .where(Forum.club_id == club_id, Forum.visibilite == VisibiliteForum.prive, Forum.etat != EtatForum.retire)
        .order_by(
            (Forum.etat == EtatForum.ouvert).desc(), func.coalesce(Forum.dernier_message_le, Forum.cree_le).desc()
        ),
        page,
    )


async def forums_publics(db: AsyncSession, axe: str | None, page: int) -> PageForums:
    requete = (
        select(Forum)
        .join(Contenu, Contenu.id == Forum.contenu_id)
        .where(
            Forum.visibilite == VisibiliteForum.public,
            Forum.etat != EtatForum.retire,
            Contenu.version_publiee_id.is_not(None),
        )
    )
    if axe:
        requete = requete.where(Contenu.axe_code == axe)
    return await _page(
        db,
        requete.order_by(
            (Forum.etat == EtatForum.ouvert).desc(), func.coalesce(Forum.dernier_message_le, Contenu.publie_le).desc()
        ),
        page,
    )
