"""Partages d'articles (spec 044, R17) : un type du moteur de modération (ADR-0009), rattaché à l'article partagé
comme un commentaire, et validé d'office comme lui (spec 078, ADR-0023).

Une déclaration se crée et se soumet en une fois. Sa nature est fixée à la déclaration : « partage » quand la personne
est l'autrice de l'article (+50 par réseau distinct), « republication » sinon (+10 une fois par article). Les points
sont crédités aussitôt, sans que l'API visite jamais le lien ; l'équipe retire un faux partage, et ses points avec.
Plafond : 3 déclarations par jour UTC (l'heure de Lomé), refusées et retirées comprises.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qsl, urlencode, urlsplit
from uuid import UUID

from sqlalchemy import exists, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.articles.service import TYPE as ARTICLE
from app.comptes.inscription import Refus
from app.comptes.models import Role, Utilisateur
from app.moderation import decisions
from app.moderation import service as moteur
from app.moderation.models import Contenu, DecisionModeration, EtatContenu, EtatVersion, VersionContenu
from app.moderation.types import TypeContenu, enregistrer, type_de
from app.partages.schemas import (
    LIEN_MAX,
    ChampsPartage,
    EtatPartagesArticle,
    MesPartages,
    Nature,
    PartageAuteur,
    ReseauPartage,
)
from app.points import service as points
from app.points.models import LigneBareme, MouvementPoints
from app.validations.models import CauseDemande, Demandeur, DemandeValidation, EtatDemande, TypeDemande

if TYPE_CHECKING:
    from app.admin.dependances import Acces

# Un article d'élève ou d'encadreur, ou un article de l'équipe (spec 061) ; pas une actualité de club.
COMMENTABLES = (ARTICLE, "article_equipe")

TYPE = "partage"
PAR_JOUR = 3
LIMITE_MIENS = 200
# Les domaines de chaque réseau ; un sous-domaine en fait partie (www., m., vm.…).
DOMAINES: dict[ReseauPartage, tuple[str, ...]] = {
    ReseauPartage.facebook: ("facebook.com", "fb.com", "fb.watch"),
    ReseauPartage.instagram: ("instagram.com",),
    ReseauPartage.tiktok: ("tiktok.com",),
    ReseauPartage.linkedin: ("linkedin.com", "lnkd.in"),
}
NOMS = {
    ReseauPartage.facebook: "Facebook",
    ReseauPartage.instagram: "Instagram",
    ReseauPartage.tiktok: "TikTok",
    ReseauPartage.linkedin: "LinkedIn",
}
# Une déclaration « vivante » : approuvée, ou en attente depuis avant la spec 078. Un refus ou un retrait libère le
# réseau, l'article et le lien.
VIVANTS = (EtatContenu.en_attente, EtatContenu.publie)
ETATS = {
    EtatContenu.en_attente: "en_attente",
    EtatContenu.publie: "approuve",
    EtatContenu.refuse: "refuse",
    EtatContenu.depublie: "retire",
}
MOTIF_RETRAIT = "Partage retiré par l'équipe."


# Les paramètres qui désignent une publication Facebook ; tous les autres (suivi, partage) sont retirés de la clé.
PARAMETRES_FACEBOOK = frozenset({"story_fbid", "fbid", "id", "v", "set"})
# Les adresses des boutons de partage eux-mêmes, et non d'une publication.
CHEMINS_DE_PARTAGE = ("/sharer", "/share.php", "/dialog", "/sharing", "/shareArticle", "/share")
_SOUS_DOMAINES = ("www.", "m.", "mobile.", "web.")


def verifier_lien(reseau: ReseauPartage, lien: str) -> str:
    """Le lien d'une publication du réseau choisi, en https. Il n'est jamais visité : seul son texte est contrôlé."""
    lien = lien.strip()
    if len(lien) > LIEN_MAX:
        raise Refus(f"Le lien fait plus de {LIEN_MAX} caractères.", 422)
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in lien):
        raise Refus("Le lien ne doit contenir ni espace ni retour à la ligne.", 422)
    try:
        morceaux = urlsplit(lien)
    except ValueError:
        raise Refus("Ce lien n'est pas valide.", 422) from None
    hote = (morceaux.hostname or "").lower().rstrip(".")
    if morceaux.scheme != "https" or not hote or morceaux.username or morceaux.password:
        raise Refus("Colle le lien complet de ta publication, qui commence par https://.", 422)
    if not any(hote == domaine or hote.endswith(f".{domaine}") for domaine in DOMAINES[reseau]):
        raise Refus(f"Ce lien n'est pas une publication {NOMS[reseau]}.", 422)
    chemin = morceaux.path.rstrip("/")
    if not chemin or any(chemin.lower().startswith(c.lower()) for c in CHEMINS_DE_PARTAGE):
        raise Refus("Colle le lien de ta publication elle-même, pas celui d'un bouton de partage.", 422)
    return lien


def cle_lien(lien: str) -> str:
    """Ce qui désigne la publication : deux écritures du même lien (www., « / » final, paramètres de suivi, ancre)
    donnent la même clé. À appeler sur un lien vérifié."""
    morceaux = urlsplit(lien)
    hote = (morceaux.hostname or "").lower().rstrip(".")
    for prefixe in _SOUS_DOMAINES:
        if hote.startswith(prefixe):
            hote = hote[len(prefixe) :]
            break
    gardes = sorted(
        (nom, valeur)
        for nom, valeur in parse_qsl(morceaux.query)
        if hote.endswith(("facebook.com", "fb.com")) and nom in PARAMETRES_FACEBOOK
    )
    requete = f"?{urlencode(gardes)}" if gardes else ""
    return f"{hote}{morceaux.path.rstrip('/').lower()}{requete}"


def cle_points(nature: Nature, article_id: UUID, auteur_id: UUID, reseau: ReseauPartage) -> str:
    """La clé du registre : une ligne au plus par article et par personne (et par réseau pour un partage)."""
    if nature == "partage":
        return f"partage:{article_id}:{auteur_id}:{reseau.value}"
    return f"republication:{article_id}:{auteur_id}"


def _titre(donnees: dict[str, Any]) -> str:
    nature = "Partage" if donnees["nature"] == "partage" else "Republication"
    return f"{nature} sur {NOMS[ReseauPartage(donnees['reseau'])]}"


def _cles(contenu: Contenu, donnees: dict[str, Any]) -> tuple[str, str]:
    """La clé d'un gain au registre, et celle d'une déclaration faite après un retrait : la première reste prise par
    la ligne annulée."""
    assert contenu.parent_id is not None
    cle = cle_points(donnees["nature"], contenu.parent_id, contenu.auteur_id, ReseauPartage(donnees["reseau"]))
    return cle, f"{cle}:{contenu.id}"


async def _crediter(db: AsyncSession, contenu: Contenu, valide_par: UUID | None) -> None:
    """À la validation : +10 (republication) ou +50 (partage) au barème actuel, sous une clé propre à l'article, à la
    personne et au réseau. Un article retiré du site entre-temps rend la validation impossible."""
    article = await db.get(Contenu, contenu.parent_id) if contenu.parent_id else None
    if article is None or article.version_publiee_id is None:
        raise Refus("L'article n'est plus en ligne" + (" : refuse ce partage." if valide_par else "."), 409)
    auteur = await db.get(Utilisateur, contenu.auteur_id)
    version = await db.get(VersionContenu, contenu.version_publiee_id)
    assert auteur is not None and version is not None
    cle, cle_suivante = _cles(contenu, version.donnees)
    # Seul un gain annulé, ou dont la baisse attend sa validation (spec 079), libère une seconde clé : un gain en cours
    # bloque toujours le doublon.
    annulation = aliased(MouvementPoints)
    gain = select(MouvementPoints.id).where(MouvementPoints.cle == cle).scalar_subquery()
    annule = await db.scalar(
        select(
            exists().where(annulation.annule_id == gain)
            | exists().where(
                DemandeValidation.mouvement_id == gain,
                DemandeValidation.type == TypeDemande.baisse_points,
                DemandeValidation.etat == EtatDemande.en_cours,
            )
        )
    )
    await points.crediter(
        db, f"{auteur.role.value}.{version.donnees['nature']}", auteur.id, cle_suivante if annule else cle,
        valide_par=valide_par,
    )  # fmt: skip


async def _annuler_points(db: AsyncSession, contenu: Contenu, par: Acces | None) -> None:
    """Crochet `au_retrait` : les points du partage retiré sont annulés, part du club comprise, dans la transaction du
    retrait. Une ligne déjà annulée ne l'est pas deux fois. Spec 079 : retirés par un super-administrateur, ils baissent
    aussitôt ; sinon, la baisse attend sa validation."""
    version = await moteur.version_retiree(db, contenu)
    cle, cle_suivante = _cles(contenu, version.donnees)
    gains = {
        g.cle: g for g in await db.scalars(select(MouvementPoints).where(MouvementPoints.cle.in_((cle, cle_suivante))))
    }
    # Déclaré après un retrait, le partage a son gain sous la seconde clé : la première appartient au partage d'avant.
    for gain in [gains[cle_suivante]] if cle_suivante in gains else list(gains.values()):
        await points.demander_annulation(
            db, gain, cause=CauseDemande.partage_retire, motif=MOTIF_RETRAIT, acces=par,
            par=Demandeur.equipe if par else Demandeur.soi, demandeur_id=contenu.auteur_id,
        )  # fmt: skip


PARTAGE = enregistrer(
    TypeContenu(
        code=TYPE,
        libelle="partage",
        schema=ChampsPartage,
        actions_auteur={Role.eleve: "eleve.partage", Role.encadreur: "encadreur.partage"},
        titre=_titre,
        lien_auteur=lambda _contenu_id: "/mon-espace#mes-partages",
        adresse=False,
        correction=False,
        avis_approbation="est validé",
        avis_retrait="a été retiré, avec les points qu'il a pu rapporter",
        domaine_droit="partages",
        retrait_par_approbation=True,
        republication=False,
        publication_d_office=True,
        crediter=_crediter,
        au_retrait=_annuler_points,
    )
)


async def _article_publie(db: AsyncSession, adresse: str) -> Contenu:
    article = await db.scalar(
        select(Contenu).where(
            Contenu.adresse == adresse, Contenu.type.in_(COMMENTABLES), Contenu.version_publiee_id.is_not(None)
        )
    )
    if article is None:
        raise moteur.Introuvable
    return article


def _debut_du_jour(instant: datetime) -> datetime:
    return instant.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


async def _du_jour(db: AsyncSession, auteur_id: UUID) -> int:
    debut = _debut_du_jour(datetime.now(UTC))
    return int(
        await db.scalar(
            select(func.count())
            .select_from(Contenu)
            .where(Contenu.auteur_id == auteur_id, Contenu.type == TYPE, Contenu.cree_le >= debut)
        )
        or 0
    )


def _nature(article: Contenu, auteur: Utilisateur) -> Nature:
    return "partage" if article.auteur_id == auteur.id else "republication"


async def _reseaux_declares(db: AsyncSession, article_id: UUID, auteur_id: UUID) -> list[ReseauPartage]:
    reseaux = await db.scalars(
        select(VersionContenu.donnees["reseau"].astext)
        .join(Contenu, Contenu.id == VersionContenu.contenu_id)
        .where(
            Contenu.type == TYPE,
            Contenu.parent_id == article_id,
            Contenu.auteur_id == auteur_id,
            Contenu.etat.in_(VIVANTS),
        )
    )
    return sorted({ReseauPartage(r) for r in reseaux.all()}, key=list(ReseauPartage).index)


# Déclaration ---------------------------------------------------------------------------------------------------


async def etat_article(db: AsyncSession, auteur: Utilisateur, adresse: str) -> EtatPartagesArticle:
    article = await _article_publie(db, adresse)
    nature = _nature(article, auteur)
    restantes = PAR_JOUR - await _du_jour(db, auteur.id)
    ligne = await db.get(LigneBareme, f"{auteur.role.value}.{nature}")
    return EtatPartagesArticle(
        nature=nature,
        reseaux_declares=await _reseaux_declares(db, article.id, auteur.id),
        restantes_aujourdhui=max(0, restantes),
        points=ligne.montant if ligne is not None and ligne.actif and ligne.montant > 0 else None,
    )


async def declarer(
    db: AsyncSession, auteur: Utilisateur, adresse: str, reseau: ReseauPartage, lien: str, adresse_ip: str
) -> PartageAuteur:
    lien = verifier_lien(reseau, lien)
    article = await _article_publie(db, adresse)
    # Sous le verrou de l'auteur : le plafond du jour et les doublons se comptent sans course.
    await moteur.verrouiller_auteur(db, auteur)
    if await _du_jour(db, auteur.id) >= PAR_JOUR:
        raise Refus(f"Tu as déjà déclaré {PAR_JOUR} partages aujourd'hui : réessaie demain.", 429)
    nature = _nature(article, auteur)
    declares = await _reseaux_declares(db, article.id, auteur.id)
    if nature == "partage" and reseau in declares:
        raise Refus(f"Tu as déjà déclaré le partage de cet article sur {NOMS[reseau]}.", 409)
    if nature == "republication" and declares:
        raise Refus("Tu as déjà déclaré la republication de cet article.", 409)
    # Sous un verrou propre à la publication : deux personnes ne la déclarent pas en même temps.
    cle = cle_lien(lien)
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:cle, 44))"), {"cle": cle})
    # Les expressions de l'index partiel `ix_version_contenu_lien_partage`, écrites telles quelles pour qu'il serve.
    deja = await db.scalar(
        select(VersionContenu.id)
        .join(Contenu, Contenu.id == VersionContenu.contenu_id)
        .where(
            text("version_contenu.donnees ? 'cle_lien' AND version_contenu.etat <> 'travail'"),
            text("(version_contenu.donnees ->> 'cle_lien') = :cle").bindparams(cle=cle),
            Contenu.type == TYPE,
            Contenu.etat.in_(VIVANTS),
        )
        .limit(1)
    )
    if deja is not None:
        raise Refus("Cette publication a déjà été déclarée.", 409)
    donnees = ChampsPartage(reseau=reseau, lien=lien, cle_lien=cle, nature=nature).model_dump(mode="json")
    contenu = await moteur.creer(db, auteur, TYPE, donnees, parent_id=article.id)
    await moteur.soumettre(db, contenu, auteur, adresse_ip)
    if type_de(TYPE).publication_d_office:
        # La page dit aussitôt à son auteur que le partage est validé : pas de notification en plus.
        await decisions.mettre_en_ligne(db, None, contenu, adresse_ip, avis=False)
    await db.commit()
    return (await _miens(db, auteur.id, contenu.id))[0]


# Mes partages --------------------------------------------------------------------------------------------------

_Article = aliased(Contenu)
_VersionArticle = aliased(VersionContenu)
# Le titre de la dernière version approuvée de l'article, jamais un brouillon de son auteur.
_titre_article = (
    select(_VersionArticle.donnees["titre"].astext)
    .where(_VersionArticle.contenu_id == _Article.id, _VersionArticle.etat == EtatVersion.approuvee)
    .order_by(_VersionArticle.numero.desc())
    .limit(1)
    .correlate(_Article)
    .scalar_subquery()
)
_motif = (
    select(DecisionModeration.motif)
    .where(DecisionModeration.contenu_id == Contenu.id)
    .order_by(DecisionModeration.decide_le.desc(), DecisionModeration.id.desc())
    .limit(1)
    .correlate(Contenu)
    .scalar_subquery()
)


async def _miens(db: AsyncSession, auteur_id: UUID, contenu_id: UUID | None = None) -> list[PartageAuteur]:
    requete = (
        select(Contenu, VersionContenu, _titre_article, _Article.adresse, _Article.version_publiee_id, _motif)
        .join(VersionContenu, VersionContenu.contenu_id == Contenu.id)
        .join(_Article, _Article.id == Contenu.parent_id)
        .where(Contenu.type == TYPE, Contenu.auteur_id == auteur_id, Contenu.etat.in_(tuple(ETATS)))
    )
    if contenu_id is not None:
        requete = requete.where(Contenu.id == contenu_id)
    lignes = (await db.execute(requete.order_by(Contenu.cree_le.desc(), Contenu.id.desc()).limit(LIMITE_MIENS))).all()
    cles = {c.id: _cles(c, v.donnees) for c, v, *_ in lignes if c.etat is EtatContenu.publie}
    montants: dict[UUID, int] = {}
    if cles:
        # Le gain, moins une éventuelle annulation motivée au registre (spec 036).
        annulation = aliased(MouvementPoints)
        gains = {
            cle: montant + int(annule)
            for cle, montant, annule in await db.execute(
                select(MouvementPoints.cle, MouvementPoints.montant, func.coalesce(annulation.montant, 0))
                .outerjoin(annulation, annulation.annule_id == MouvementPoints.id)
                .where(
                    MouvementPoints.utilisateur_id == auteur_id,
                    MouvementPoints.cle.in_([cle for paire in cles.values() for cle in paire]),
                )
            )
        }
        # Un partage déclaré après un retrait a son gain sous la seconde clé ; sinon, sous la première.
        for partage_id, (cle, cle_suivante) in cles.items():
            if (montant := gains.get(cle_suivante, gains.get(cle))) is not None:
                montants[partage_id] = montant
    return [
        PartageAuteur(
            id=contenu.id,
            article_titre=titre or "",
            # Le lien vers l'article seulement s'il est en ligne : sinon la page serait introuvable.
            article_adresse=adresse if en_ligne else None,
            reseau=ReseauPartage(version.donnees["reseau"]),
            lien=str(version.donnees["lien"]),
            nature=version.donnees["nature"],
            etat=ETATS[contenu.etat],  # type: ignore[arg-type]
            motif=motif if contenu.etat in (EtatContenu.refuse, EtatContenu.depublie) else None,
            points=montants.get(contenu.id),
            declare_le=contenu.cree_le,
        )
        for contenu, version, titre, adresse, en_ligne, motif in lignes
    ]


async def mes_partages(db: AsyncSession, auteur: Utilisateur) -> MesPartages:
    return MesPartages(partages=await _miens(db, auteur.id))
