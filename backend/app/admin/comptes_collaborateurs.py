"""Informations de compte d'un collaborateur (spec 059) : nom, prénom, identifiant, et e-mail confirmé par un lien."""

import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.auteur import toujours_super_admin
from app.admin.collaborateurs import (
    annuler_demande,
    charger,
    droits_sensibles,
    envoyer_invitation,
    nouvelle_invitation,
    protection,
    valider_email,
    verifier_modifiable,
)
from app.admin.dependances import Acces
from app.admin.double_auth import double_auth_active
from app.admin.erreurs import Refus
from app.admin.journal import journaliser
from app.admin.models import ChangementEmail, Collaborateur
from app.admin.roles import fin_du_delai
from app.admin.schemas import CompteEntree, EmailEntree
from app.comptes.models import StatutCompte, Utilisateur
from app.comptes.service import (
    FORMAT_IDENTIFIANT,
    VIOLATION_UNICITE,
    annuler_liens,
    couper_sessions,
    empreinte,
    normaliser,
)
from app.config import settings
from app.courriel import envoi as courriel
from app.courriel import messages
from app.courriel.gabarit import Courriel

logger = logging.getLogger(__name__)

DUREE_LIEN = timedelta(hours=24)
EMAIL_PRIS = "Cet e-mail est déjà utilisé par un compte ou une invitation."


class LienInvalide(Exception):
    """Lien inconnu, expiré, déjà utilisé, remplacé, ou compte devenu inéligible."""


async def prevenir(adresse: str | None, message: Courriel) -> None:
    """Un avis : s'il ne part pas, l'opération est faite quand même."""
    try:
        if adresse:
            await courriel.envoyer(adresse, message.sujet, message.texte, html=message.html)
    except courriel.EnvoiImpossible:
        logger.error("Un avis à un collaborateur n'a pas pu partir.")


async def _compte(db: AsyncSession, collaborateur: Collaborateur) -> Utilisateur | None:
    """Le compte, verrouillé. `key_share` : l'ouverture d'une session, qui ne fait que le référencer, n'attend pas."""
    if collaborateur.utilisateur_id is None:
        return None
    return await db.get(
        Utilisateur, collaborateur.utilisateur_id, with_for_update={"key_share": True}, populate_existing=True
    )


async def _ecrire(db: AsyncSession, message: str) -> None:
    try:
        await db.flush()
    except IntegrityError as erreur:
        await db.rollback()
        if getattr(erreur.orig, "sqlstate", None) != VIOLATION_UNICITE:
            raise
        raise Refus(message) from None


async def modifier(
    db: AsyncSession, auteur: Acces, collaborateur_id: UUID, entree: CompteEntree, ip: str
) -> Collaborateur:
    collaborateur = await charger(db, collaborateur_id, verrou=True)
    await verifier_modifiable(db, collaborateur, entree.version)
    utilisateur = await _compte(db, collaborateur)
    identifiant = normaliser(entree.identifiant) if entree.identifiant else None
    if utilisateur is None and identifiant:
        raise Refus("Cette personne choisira son identifiant en activant son compte.", 422)
    if utilisateur is not None and not FORMAT_IDENTIFIANT.fullmatch(identifiant or ""):
        raise Refus("L'identifiant doit contenir de 3 à 30 lettres, chiffres, points, tirets ou « _ ».", 422)
    await toujours_super_admin(db, auteur)
    avant: dict[str, Any] = {"prenom": collaborateur.prenom, "nom": collaborateur.nom}
    apres: dict[str, Any] = {"prenom": entree.prenom, "nom": entree.nom}
    if utilisateur is not None:
        avant["identifiant"], apres["identifiant"] = utilisateur.identifiant, identifiant
    if avant == apres:
        raise Refus("Rien n'a changé.", 422)
    collaborateur.prenom, collaborateur.nom = entree.prenom, entree.nom
    collaborateur.version += 1
    change = False
    if utilisateur is not None and identifiant:
        change = utilisateur.identifiant != identifiant
        utilisateur.prenom, utilisateur.nom, utilisateur.identifiant = entree.prenom, entree.nom, identifiant
    await _ecrire(db, "Cet identifiant est déjà pris.")
    champs = [c for c in avant if avant[c] != apres[c]]
    journaliser(
        db, "collaborateur_compte_modifie", auteur.utilisateur, cible_type="collaborateur", cible_id=collaborateur.id,
        details={"avant": {c: avant[c] for c in champs}, "apres": {c: apres[c] for c in champs},
                 "motif": entree.motif}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    if change and identifiant:
        await prevenir(collaborateur.email, messages.identifiant_change(collaborateur.prenom, identifiant))
    return collaborateur


async def _email_libre(db: AsyncSession, email: str, collaborateur: Collaborateur) -> bool:
    compte = select(Utilisateur.id).where(Utilisateur.email == email)
    if collaborateur.utilisateur_id:
        compte = compte.where(Utilisateur.id != collaborateur.utilisateur_id)
    autre = select(Collaborateur.id).where(Collaborateur.email == email, Collaborateur.id != collaborateur.id)
    return not (await db.scalar(compte) or await db.scalar(autre))


async def _verifier_email(
    db: AsyncSession, collaborateur: Collaborateur, utilisateur: Utilisateur | None, email: str, version: int
) -> None:
    await verifier_modifiable(db, collaborateur, version)
    if email == collaborateur.email:
        raise Refus("C'est déjà son adresse.", 422)
    if not await _email_libre(db, email, collaborateur):
        raise Refus(EMAIL_PRIS)
    if utilisateur is None:
        return
    if fin_du_delai(collaborateur.double_auth_reinitialisee_le):
        raise Refus("La double authentification de ce compte vient d'être réinitialisée : attends 24 heures.")
    if not await _joignable(db, collaborateur, utilisateur):
        raise Refus("Ce compte n'est pas actif, son accès a pris fin, ou sa double authentification manque.")
    if protection(collaborateur):
        raise Refus("L'adresse de ce compte vient de changer : attends 24 heures.")


async def _joignable(db: AsyncSession, collaborateur: Collaborateur, utilisateur: Utilisateur) -> bool:
    """Compte actif, accès en cours, et double authentification active si ses droits l'exigent : sans elle, la nouvelle
    adresse suffirait à prendre le compte."""
    if utilisateur.statut is not StatutCompte.actif or fin_du_delai(collaborateur.double_auth_reinitialisee_le):
        return False
    if collaborateur.fin_acces and collaborateur.fin_acces <= datetime.now(UTC):
        return False
    return not await droits_sensibles(db, collaborateur) or await double_auth_active(db, utilisateur.id)


async def changer_email(
    db: AsyncSession, auteur: Acces, collaborateur_id: UUID, entree: EmailEntree, ip: str
) -> tuple[Collaborateur, str]:
    """Le code de l'auteur est déjà vérifié. Pour un compte activé, les deux e-mails partent avant l'écriture, sans
    verrou : si l'un ne part pas, aucune demande n'existe. Tout est relu ensuite, sous verrou."""
    email = valider_email(entree.email)
    collaborateur = await charger(db, collaborateur_id)
    if collaborateur.utilisateur_id is None:
        return await _changer_email_invite(db, auteur, collaborateur_id, email, entree, ip)
    utilisateur = await db.get(Utilisateur, collaborateur.utilisateur_id, populate_existing=True)
    await _verifier_email(db, collaborateur, utilisateur, email, entree.version)
    ancienne, prenom = collaborateur.email, collaborateur.prenom
    jeton = secrets.token_urlsafe(32)
    lien = f"{settings.site_origine.rstrip('/')}/courriel/confirmer?jeton={jeton}"
    await db.commit()
    try:
        nouveau = messages.confirmer_email(prenom, lien, int(DUREE_LIEN.total_seconds() // 3600))
        await courriel.envoyer(email, nouveau.sujet, nouveau.texte, html=nouveau.html)
        avis = messages.email_va_changer(prenom)
        await courriel.envoyer(ancienne, avis.sujet, avis.texte, html=avis.html)
    except courriel.EnvoiImpossible:
        raise Refus("L'e-mail n'a pas pu partir : rien n'a changé, réessaie dans un moment.", 503) from None

    collaborateur = await charger(db, collaborateur_id, verrou=True)
    await _verifier_email(db, collaborateur, await _compte(db, collaborateur), email, entree.version)
    await toujours_super_admin(db, auteur)
    await annuler_demande(db, collaborateur.id)
    db.add(
        ChangementEmail(
            collaborateur_id=collaborateur.id,
            email=email,
            jeton_hash=empreinte(jeton),
            expire_le=datetime.now(UTC) + DUREE_LIEN,
        )
    )
    collaborateur.version += 1
    journaliser(
        db, "collaborateur_email_demande", auteur.utilisateur, cible_type="collaborateur", cible_id=collaborateur.id,
        details={"avant": ancienne, "apres": email, "motif": entree.motif}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return collaborateur, lien


async def _changer_email_invite(
    db: AsyncSession, auteur: Acces, collaborateur_id: UUID, email: str, entree: EmailEntree, ip: str
) -> tuple[Collaborateur, str]:
    collaborateur = await charger(db, collaborateur_id, verrou=True)
    if collaborateur.utilisateur_id is not None:
        raise Refus("Ce compte vient d'être activé. Recharge la page.")
    await _verifier_email(db, collaborateur, None, email, entree.version)
    await toujours_super_admin(db, auteur)
    ancienne, collaborateur.email = collaborateur.email, email
    collaborateur.version += 1
    await _ecrire(db, EMAIL_PRIS)
    invitation, lien = await nouvelle_invitation(db, collaborateur, auteur.utilisateur, expedier=False)
    journaliser(
        db, "collaborateur_email_change", auteur.utilisateur, cible_type="collaborateur", cible_id=collaborateur.id,
        details={"avant": ancienne, "apres": email, "motif": entree.motif}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    # L'envoi vient après, sans verrou : un serveur de courriel lent ne bloque ni cette fiche ni un rôle.
    await envoyer_invitation(collaborateur, auteur.utilisateur, invitation, lien)
    await db.commit()
    return collaborateur, lien


async def annuler(db: AsyncSession, auteur: Acces, collaborateur_id: UUID, motif: str, ip: str) -> Collaborateur:
    collaborateur = await charger(db, collaborateur_id, verrou=True)
    await toujours_super_admin(db, auteur)
    if not await annuler_demande(db, collaborateur.id):
        raise Refus("Aucun changement d'adresse en attente.")
    collaborateur.version += 1
    journaliser(
        db, "collaborateur_email_annule", auteur.utilisateur, cible_type="collaborateur", cible_id=collaborateur.id,
        details={"motif": motif}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return collaborateur


# Confirmation (public, avec le jeton) -----------------------------------------------------------------------


async def _demande(
    db: AsyncSession, jeton: str, *, verrou: bool = False
) -> tuple[ChangementEmail, Collaborateur, Utilisateur]:
    requete = select(ChangementEmail).where(ChangementEmail.jeton_hash == empreinte(jeton))
    demande = await db.scalar(requete)
    if demande is None:
        raise LienInvalide
    # Le collaborateur, puis le compte, puis la demande : comme partout.
    collaborateur = await charger(db, demande.collaborateur_id, verrou=verrou)
    if verrou:
        utilisateur = await _compte(db, collaborateur)
        demande = await db.scalar(requete.with_for_update().execution_options(populate_existing=True))
    else:
        utilisateur = await db.get(Utilisateur, collaborateur.utilisateur_id)
    if (
        demande is None
        or demande.confirme_le is not None
        or demande.annule_le is not None
        or demande.expire_le <= datetime.now(UTC)
        or utilisateur is None
        or not await _joignable(db, collaborateur, utilisateur)
    ):
        raise LienInvalide
    return demande, collaborateur, utilisateur


async def info(db: AsyncSession, jeton: str) -> tuple[str, str]:
    demande, collaborateur, _ = await _demande(db, jeton)
    return collaborateur.prenom, demande.email


async def confirmer(db: AsyncSession, jeton: str, ip: str) -> None:
    demande, collaborateur, utilisateur = await _demande(db, jeton, verrou=True)
    if not await _email_libre(db, demande.email, collaborateur):
        raise Refus(EMAIL_PRIS)
    maintenant = datetime.now(UTC)
    ancienne = collaborateur.email
    collaborateur.email = utilisateur.email = demande.email
    utilisateur.email_confirme_le = maintenant
    collaborateur.email_change_le = maintenant
    collaborateur.version += 1
    demande.confirme_le = maintenant
    await _ecrire(db, EMAIL_PRIS)
    await couper_sessions(db, utilisateur.id)
    await annuler_liens(db, utilisateur.id)
    journaliser(
        db, "collaborateur_email_change", utilisateur, cible_type="collaborateur", cible_id=collaborateur.id,
        details={"avant": ancienne, "apres": demande.email}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
