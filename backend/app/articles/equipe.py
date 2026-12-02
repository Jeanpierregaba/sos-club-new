"""Articles de l'équipe nationale (spec 061) : rédigés dans l'espace administrateur, signés « Équipe nationale des
Clubs Santé ». Un article de l'équipe appartient à l'équipe : tout collaborateur qui a le droit « Contenus » le
modifie. Avec « Contenus : approuver », il le publie sans passer par la file ; sinon, il l'envoie en relecture, et
seul un collaborateur qui a ce droit le décide (domaine de droits du type, comme l'agenda). Aucun point.

La rédaction, la relecture et les photos reprennent le service des articles ; ce module ajoute la liste, la
publication directe et le retrait du site."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.articles import service, une
from app.articles.models import ArticleALaUne
from app.articles.schemas import (
    ArticleEcriture,
    ArticleEquipe,
    ArticlesEquipe,
    ChampsArticle,
    ResumeArticleEquipe,
    UneActuelle,
)
from app.comptes.inscription import Refus
from app.moderation import decisions
from app.moderation import service as moteur
from app.moderation.models import Contenu, EtatContenu, EtatVersion
from app.moderation.service import Introuvable
from app.moderation.types import TypeContenu, enregistrer

TYPE = "article_equipe"

enregistrer(
    TypeContenu(
        code=TYPE,
        libelle="article",
        schema=ChampsArticle,
        actions_auteur={},
        titre=lambda donnees: str(donnees["titre"]),
        lien_auteur=lambda contenu_id: f"/admin/articles/{contenu_id}",
        domaine_droit="contenus",
        collectif=True,
        # L'équipe peut préparer plusieurs articles à la fois ; le plafond garde la file lisible.
        max_en_attente=50,
        motif_min=10,
        au_retrait=une.liberer,
    )
)


async def _a_la_une(db: AsyncSession, contenu_id: UUID) -> bool:
    return await db.scalar(select(ArticleALaUne.contenu_id)) == contenu_id


async def article(db: AsyncSession, contenu: Contenu) -> ArticleEquipe:
    vue = await service.article_auteur(db, contenu)
    return ArticleEquipe(**vue.model_dump(), a_la_une=await _a_la_une(db, contenu.id))


async def lister(db: AsyncSession, etat: EtatContenu | None) -> ArticlesEquipe:
    requete = select(Contenu).where(Contenu.type == TYPE).order_by(Contenu.modifie_le.desc(), Contenu.id.desc())
    if etat is not None:
        requete = requete.where(Contenu.etat == etat)
    choisi = await db.scalar(select(ArticleALaUne.contenu_id))
    articles = []
    for contenu in await db.scalars(requete.limit(500)):
        visible = await moteur.version_visible_auteur(db, contenu)
        articles.append(
            ResumeArticleEquipe(
                id=contenu.id,
                titre=visible.donnees["titre"],
                etat=contenu.etat,
                en_ligne=contenu.version_publiee_id is not None,
                adresse=contenu.adresse,
                modifie_le=contenu.modifie_le,
                axe_code=visible.donnees.get("axe_code"),
                a_la_une=contenu.id == choisi,
            )
        )
    return ArticlesEquipe(articles=articles, une=await _une_actuelle(db))


async def _une_actuelle(db: AsyncSession) -> UneActuelle | None:
    contenu_id = await une.contenu_choisi(db)
    if contenu_id is None:
        return None
    contenu = await db.get(Contenu, contenu_id)
    assert contenu is not None and contenu.adresse is not None
    publiee = await moteur.version(db, contenu.version_publiee_id)
    assert publiee is not None
    nature = {"actualite": "actualite", TYPE: "equipe"}.get(contenu.type, "article")
    return UneActuelle(adresse=contenu.adresse, titre=publiee.donnees["titre"], nature=nature)  # type: ignore[arg-type]


async def creer(db: AsyncSession, acces: Acces, entree: ArticleEcriture, ip: str) -> ArticleEquipe:
    """Un brouillon de l'équipe ; la création est journalisée : tout collaborateur autorisé peut ensuite le modifier."""
    await service.verifier_axe(db, entree.axe_code, None)
    contenu = await moteur.creer(db, acces.utilisateur, TYPE, service.donnees(entree))
    journaliser(
        db, "article_equipe_cree", acces.utilisateur, cible_type="contenu", cible_id=contenu.id, perimetre="national",
        details={}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await article(db, contenu)


async def modifier(db: AsyncSession, acces: Acces, contenu_id: UUID, entree: ArticleEcriture, ip: str) -> ArticleEquipe:
    contenu = await moteur.contenu_de(db, acces.utilisateur, contenu_id, TYPE, verrouiller=True)
    moteur.verifier_version(contenu, entree.version)
    actuelle = await moteur.version_visible_auteur(db, contenu)
    await service.verifier_axe(db, entree.axe_code, actuelle.donnees.get("axe_code"))
    await moteur.modifier(db, contenu, service.donnees(entree))
    journaliser(
        db, "article_equipe_modifie", acces.utilisateur, cible_type="contenu", cible_id=contenu.id, perimetre="national",
        details={}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await article(db, contenu)


async def _de_lequipe(db: AsyncSession, contenu_id: UUID, version: int) -> Contenu:
    contenu = await db.get(Contenu, contenu_id, with_for_update=True, populate_existing=True)
    if contenu is None or contenu.type != TYPE:
        raise Introuvable
    moteur.verifier_version(contenu, version)
    return contenu


async def publier(db: AsyncSession, acces: Acces, contenu_id: UUID, version: int, ip: str) -> ArticleEquipe:
    """Met en ligne la version de travail : un brouillon, une version en relecture, une révision d'un article publié
    ou un article retiré du site (republication, à la même adresse)."""
    contenu = await _de_lequipe(db, contenu_id, version)
    if contenu.etat is EtatContenu.refuse:
        raise Refus("Cet article a été refusé : il ne peut plus être publié.", 409)
    if contenu.etat is EtatContenu.depublie:
        await moteur.ouvrir_travail(db, contenu)
    travail = await moteur.version(db, contenu.version_travail_id)
    if travail is None or travail.etat not in {EtatVersion.travail, EtatVersion.soumise}:
        raise Refus("Rien de nouveau à publier : modifie l'article d'abord.", 409)
    if travail.etat is EtatVersion.travail:
        # Publier sans relecture : la version passe par l'état « soumise », comme une version approuvée dans la file.
        travail.etat = EtatVersion.soumise
        travail.soumise_le = datetime.now(UTC)
        contenu.soumis_le = travail.soumise_le
    contenu.dre_code = None
    # Celui qui publie son propre article n'a pas besoin d'en être prévenu.
    await decisions.mettre_en_ligne(db, acces, contenu, ip, avis=contenu.auteur_id != acces.utilisateur.id)
    await db.commit()
    return await article(db, contenu)


async def retirer_du_site(
    db: AsyncSession, acces: Acces, contenu_id: UUID, version: int, motif: str, ip: str
) -> ArticleEquipe:
    contenu = await _de_lequipe(db, contenu_id, version)
    await decisions.retirer_du_site(
        db, acces, contenu, motif.strip(), ip, avis=contenu.auteur_id != acces.utilisateur.id
    )
    await db.commit()
    return await article(db, contenu)
