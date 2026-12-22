"""L'article à la une de l'accueil et du magazine (spec 061). L'équipe choisit un article publié, de n'importe quel
type d'article ; à défaut, la une est le dernier publié. Un article qui quitte le site perd sa place."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.articles.models import ArticleALaUne
from app.comptes.inscription import Refus
from app.moderation.models import Contenu
from app.moderation.service import Introuvable

# Les types qui se lisent comme des articles : l'article d'un élève ou d'un encadreur, l'actualité d'un club et
# l'article de l'équipe. `public.TYPES` les reprend.
TYPES_ARTICLES = ("article", "actualite", "article_equipe")


async def contenu_choisi(db: AsyncSession) -> UUID | None:
    """L'article choisi par l'équipe, s'il est encore en ligne."""
    return await db.scalar(
        select(ArticleALaUne.contenu_id)
        .join(Contenu, Contenu.id == ArticleALaUne.contenu_id)
        .where(Contenu.version_publiee_id.is_not(None))
    )


async def choisir(db: AsyncSession, acces: Acces, adresse: str, ip: str) -> None:
    # Verrou partagé : un retrait du site ne peut pas passer entre la vérification et le choix.
    contenu = await db.scalar(
        select(Contenu).where(Contenu.adresse == adresse, Contenu.type.in_(TYPES_ARTICLES)).with_for_update(read=True)
    )
    if contenu is None:
        raise Introuvable
    if contenu.version_publiee_id is None:
        raise Refus("Cet article n'est pas en ligne : seul un article publié peut être à la une.", 422)
    if await db.scalar(select(ArticleALaUne.contenu_id)) == contenu.id:
        return
    await db.execute(
        insert(ArticleALaUne)
        .values(id=1, contenu_id=contenu.id, choisi_par_id=acces.utilisateur.id, choisi_le=datetime.now(UTC))
        .on_conflict_do_update(
            index_elements=[ArticleALaUne.id],
            set_={"contenu_id": contenu.id, "choisi_par_id": acces.utilisateur.id, "choisi_le": datetime.now(UTC)},
        )
    )
    journaliser(
        db, "article_a_la_une", acces.utilisateur, cible_type="contenu", cible_id=contenu.id, perimetre="national",
        details={"adresse": adresse}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()


async def retirer_le_choix(db: AsyncSession, acces: Acces, ip: str) -> None:
    ancien = await db.scalar(delete(ArticleALaUne).returning(ArticleALaUne.contenu_id))
    if ancien is not None:
        journaliser(
            db, "article_retire_de_la_une", acces.utilisateur, cible_type="contenu", cible_id=ancien,
            perimetre="national", details={}, adresse_ip=ip,
        )  # fmt: skip
    await db.commit()


async def liberer(db: AsyncSession, contenu: Contenu, _par: Acces | None) -> None:
    """Crochet `au_retrait` : l'article qui quitte le site perd la une, dans la transaction du retrait."""
    await db.execute(delete(ArticleALaUne).where(ArticleALaUne.contenu_id == contenu.id))
