"""« Mot de passe oublié » par e-mail (spec 039).

Un lien n'est envoyé qu'à une adresse fiable : un visiteur dont l'adresse est confirmée par code (spec 030), ou un
encadrant activé par l'équipe. Jamais à un élève (adresse facultative, non vérifiée), à un collaborateur de l'admin
ou à un compte suspendu. La réponse est la même dans tous les cas. Le jeton n'est gardé qu'en empreinte ; le lien
sert une fois, pendant 30 minutes, et un lien plus récent annule le précédent.

Un collaborateur reçoit son lien d'un super-administrateur seulement (spec 055), par une porte séparée.
"""

import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.journal import journaliser
from app.admin.models import Collaborateur
from app.comptes.models import LienMotDePasse, Role, StatutCompte, TentativeConnexion, Utilisateur
from app.comptes.motdepasse import hacher
from app.comptes.service import (
    LONGUEUR_MAX_MOT_DE_PASSE,
    LONGUEUR_MIN_MOT_DE_PASSE,
    CompteInvalide,
    TropDEssais,
    acces_termine,
    annuler_liens,
    couper_sessions,
    empreinte,
)
from app.config import settings
from app.courriel import messages
from app.courriel.envoi import EnvoiImpossible, envoyer
from app.courriel.gabarit import Courriel
from app.encadreurs.models import Encadreur, EtatVerification

logger = logging.getLogger(__name__)

DUREE = timedelta(minutes=30)
MINUTES = int(DUREE.total_seconds() // 60)
PAR_HEURE = 3
CONSERVATION = timedelta(days=7)


class LienInvalide(Exception):
    """Lien inconnu, expiré, déjà utilisé, remplacé, ou compte devenu inéligible."""


@dataclass(frozen=True)
class Envoi:
    destinataire: str
    courriel: Courriel


async def eligible(db: AsyncSession, utilisateur: Utilisateur) -> bool:
    """Les comptes qui demandent eux-mêmes un lien. Jamais un collaborateur : la demande est publique."""
    if utilisateur.statut is not StatutCompte.actif or not utilisateur.email:
        return False
    if utilisateur.role is Role.visiteur:
        return utilisateur.email_confirme_le is not None
    if utilisateur.role is Role.encadreur:
        encadreur = await db.get(Encadreur, utilisateur.id)
        # Spec 077 : un changement d'établissement à valider ne retire pas sa confiance à une adresse déjà validée.
        return encadreur is not None and (
            encadreur.etat is EtatVerification.actif or encadreur.etablissement_precedent_id is not None
        )
    return False


async def _collaborateur_joignable(db: AsyncSession, utilisateur: Utilisateur) -> bool:
    """Un collaborateur à qui un super-administrateur peut envoyer un lien (spec 055) : actif, accès en cours."""
    if utilisateur.role is not Role.admin or utilisateur.statut is not StatutCompte.actif or not utilisateur.email:
        return False
    profil = await db.scalar(select(Collaborateur.id).where(Collaborateur.utilisateur_id == utilisateur.id))
    return profil is not None and not await acces_termine(db, utilisateur)


async def _limiter_adresse(db: AsyncSession, adresse_ip: str) -> None:
    """Une limite propre aux demandes de lien, par adresse IP : une école derrière une seule adresse garde de la
    marge, et les connexions ne sont pas touchées. La clé est en majuscules : aucune saisie d'identifiant, toujours
    mise en minuscules, ne peut la produire pour bloquer une adresse à distance."""
    cle = empreinte(f"OUBLI:{adresse_ip}")
    # Adresse préfixée et essai « en cours » : ces lignes ne comptent jamais parmi les échecs de connexion.
    db.add(TentativeConnexion(cle_hash=cle, adresse_ip=f"oubli:{adresse_ip}"[:45]))
    await db.commit()
    debut = datetime.now(UTC) - timedelta(minutes=settings.fenetre_essais_minutes)
    nombre = await db.scalar(
        select(func.count())
        .select_from(TentativeConnexion)
        .where(TentativeConnexion.cle_hash == cle, TentativeConnexion.cree_le > debut)
    )
    if (nombre or 0) > settings.oubli_max_adresse:
        raise TropDEssais


def _adresse_du_lien(jeton: str) -> str:
    return f"{settings.site_origine.rstrip('/')}/mot-de-passe/nouveau?jeton={jeton}"


async def _enregistrer_lien(db: AsyncSession, utilisateur: Utilisateur, jeton: str) -> None:
    """Un nouveau lien, qui annule les précédents. Le compte est verrouillé par l'appelant, qui valide la transaction."""
    await annuler_liens(db, utilisateur.id)
    maintenant = datetime.now(UTC)
    db.add(
        LienMotDePasse(
            utilisateur_id=utilisateur.id, jeton_hash=empreinte(jeton), cree_le=maintenant, expire_le=maintenant + DUREE
        )
    )


class CompteChangePendantLEnvoi(Exception):
    """L'e-mail est parti, mais son lien n'existe pas : le compte a été suspendu ou modifié entre-temps."""


async def envoyer_a_un_collaborateur(db: AsyncSession, utilisateur_id: UUID) -> bool:
    """Envoie un lien à un collaborateur (spec 055). Faux si son compte ne peut pas en recevoir. Lève EnvoiImpossible si
    l'e-mail ne part pas : rien n'est écrit, et un lien précédent sert toujours.

    L'e-mail part avant l'écriture du lien, sans verrou ni transaction ouverte : un envoi lent ne bloque ni une
    suspension, ni une connexion, ni la demande publique, dont l'attente trahirait ce compte. Le compte est relu
    ensuite, sous verrou : suspendu pendant l'envoi, il n'a pas de lien (CompteChangePendantLEnvoi). Le lien n'est rendu
    qu'à son destinataire. L'appelant écrit le journal et valide la transaction."""
    utilisateur = await db.get(Utilisateur, utilisateur_id, populate_existing=True)
    if utilisateur is None or not utilisateur.email or not await _collaborateur_joignable(db, utilisateur):
        return False
    jeton = secrets.token_urlsafe(32)
    message = messages.lien_mot_de_passe_collaborateur(utilisateur.prenom, _adresse_du_lien(jeton), MINUTES)
    destinataire = utilisateur.email
    await db.commit()
    await envoyer(destinataire, message.sujet, message.texte, message.html)

    utilisateur = await db.get(Utilisateur, utilisateur_id, with_for_update={"key_share": True}, populate_existing=True)
    if utilisateur is None or utilisateur.email != destinataire or not await _collaborateur_joignable(db, utilisateur):
        raise CompteChangePendantLEnvoi
    await _enregistrer_lien(db, utilisateur, jeton)
    await db.flush()
    return True


async def demander(db: AsyncSession, email: str, adresse_ip: str) -> Envoi | None:
    """Prépare le lien si l'adresse est fiable ; sinon ne fait rien. L'appelant répond toujours la même chose et
    envoie l'e-mail après la réponse."""
    await _limiter_adresse(db, adresse_ip)
    maintenant = datetime.now(UTC)
    try:
        adresse = validate_email(email.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        return None
    # La purge a sa propre transaction : ses verrous ne se mêlent pas à celui du compte.
    await db.execute(delete(LienMotDePasse).where(LienMotDePasse.cree_le < maintenant - CONSERVATION))
    await db.commit()
    # Seuls les profils qui demandent eux-mêmes : un collaborateur n'est jamais verrouillé ici, son temps de réponse
    # reste celui d'une adresse inconnue.
    utilisateur = await db.scalar(
        select(Utilisateur)
        .where(Utilisateur.email == adresse, Utilisateur.role.in_((Role.visiteur, Role.encadreur)))
        .with_for_update()
    )
    if utilisateur is None or not await eligible(db, utilisateur):
        await db.commit()
        return None
    recents = await db.scalar(
        select(func.count())
        .select_from(LienMotDePasse)
        .where(
            LienMotDePasse.utilisateur_id == utilisateur.id, LienMotDePasse.cree_le > maintenant - timedelta(hours=1)
        )
    )
    if (recents or 0) >= PAR_HEURE:
        await db.commit()
        return None
    jeton = secrets.token_urlsafe(32)
    await _enregistrer_lien(db, utilisateur, jeton)
    journaliser(
        db, "lien_mot_de_passe_envoye", utilisateur, cible_type="utilisateur", cible_id=utilisateur.id,
        adresse_ip=adresse_ip,
    )  # fmt: skip
    await db.commit()
    lien = messages.lien_mot_de_passe(utilisateur.prenom, _adresse_du_lien(jeton), MINUTES)
    return Envoi(utilisateur.email or "", lien)


async def expedier(envoi: Envoi) -> None:
    """Après la réponse : un échec ne change rien pour la personne, qui peut réessayer. Rien de personnel au log."""
    try:
        await envoyer(envoi.destinataire, envoi.courriel.sujet, envoi.courriel.texte, envoi.courriel.html)
    except EnvoiImpossible:
        logger.error("Le lien « mot de passe oublié » n'a pas pu partir.")


async def _lien(db: AsyncSession, jeton: str, *, verrouiller: bool = False) -> tuple[LienMotDePasse, Utilisateur]:
    requete = select(LienMotDePasse).where(LienMotDePasse.jeton_hash == empreinte(jeton))
    lien = await db.scalar(requete)
    utilisateur = None
    if lien is not None:
        # Le compte d'abord, puis ses liens : comme `annuler_liens`, pour que deux opérations ne s'interbloquent pas.
        # `key_share` laisse passer l'ouverture d'une session du compte, qui ne fait que le référencer.
        verrou = {"key_share": True} if verrouiller else None
        utilisateur = await db.get(Utilisateur, lien.utilisateur_id, with_for_update=verrou, populate_existing=True)
        if verrouiller:
            lien = await db.scalar(requete.with_for_update().execution_options(populate_existing=True))
    if (
        lien is None
        or lien.utilise_le is not None
        or lien.remplace_le is not None
        or lien.expire_le <= datetime.now(UTC)
    ):
        raise LienInvalide
    if utilisateur is None or not (await eligible(db, utilisateur) or await _collaborateur_joignable(db, utilisateur)):
        raise LienInvalide
    return lien, utilisateur


async def lien_valide(db: AsyncSession, jeton: str) -> bool:
    try:
        await _lien(db, jeton)
    except LienInvalide:
        return False
    return True


async def choisir(db: AsyncSession, jeton: str, nouveau: str, adresse_ip: str) -> None:
    if not LONGUEUR_MIN_MOT_DE_PASSE <= len(nouveau) <= LONGUEUR_MAX_MOT_DE_PASSE:
        raise CompteInvalide(f"Le mot de passe doit contenir au moins {LONGUEUR_MIN_MOT_DE_PASSE} caractères.")
    lien, utilisateur = await _lien(db, jeton, verrouiller=True)
    maintenant = datetime.now(UTC)
    utilisateur.mot_de_passe_hash = await hacher(nouveau)
    utilisateur.mot_de_passe_provisoire_le = None
    # Ouvrir le lien prouve que la personne lit cette adresse.
    utilisateur.email_confirme_le = utilisateur.email_confirme_le or maintenant
    lien.utilise_le = maintenant
    await couper_sessions(db, utilisateur.id)
    journaliser(
        db, "mot_de_passe_choisi", utilisateur, cible_type="utilisateur", cible_id=utilisateur.id,
        adresse_ip=adresse_ip,
    )  # fmt: skip
    await db.commit()
