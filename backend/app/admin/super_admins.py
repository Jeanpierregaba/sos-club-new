"""Nommer ou retirer un super-administrateur (spec 059). Le code de l'auteur est déjà vérifié par la route."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.auteur import toujours_super_admin
from app.admin.collaborateurs import (
    charger,
    droits_de,
    il_reste_un_super_admin,
    pas_soi_meme,
    protection,
    remplacer_droits,
    utilisateur_du,
    verifier_modifiable,
    verrouiller_super_admins,
)
from app.admin.comptes_collaborateurs import prevenir
from app.admin.dependances import Acces
from app.admin.double_auth import double_auth_active
from app.admin.erreurs import Refus
from app.admin.journal import journaliser
from app.admin.models import Collaborateur
from app.admin.roles import droits_valides, role_a_donner, textes
from app.admin.schemas import RetraitSuperAdminEntree, SuperAdminEntree
from app.comptes.models import StatutCompte
from app.courriel import messages


async def _auteur_toujours_super_admin(db: AsyncSession, auteur: Acces) -> None:
    """Relu sous le verrou : deux super-administrateurs qui se retirent l'un l'autre ne réussissent pas tous les deux."""
    await charger(db, auteur.collaborateur.id, verrou=True)
    await toujours_super_admin(db, auteur)


async def nommer(
    db: AsyncSession, auteur: Acces, collaborateur_id: UUID, entree: SuperAdminEntree, ip: str
) -> Collaborateur:
    await verrouiller_super_admins(db)
    await _auteur_toujours_super_admin(db, auteur)
    collaborateur = await charger(db, collaborateur_id, verrou=True)
    pas_soi_meme(auteur, collaborateur)
    await verifier_modifiable(db, collaborateur, entree.version)
    utilisateur = await utilisateur_du(db, collaborateur)
    if collaborateur.super_admin:
        raise Refus("Cette personne est déjà super-administrateur.")
    if utilisateur.statut is not StatutCompte.actif:
        raise Refus("Ce compte n'est pas actif.")
    if collaborateur.perimetre_dre or collaborateur.fin_acces:
        raise Refus("Un super-administrateur est national et sans date de fin d'accès.", 422)
    if not await double_auth_active(db, utilisateur.id):
        raise Refus("Cette personne doit d'abord activer sa double authentification.")
    if protection(collaborateur):
        raise Refus("L'adresse de ce compte vient de changer : attends 24 heures.")
    details = {
        "role_avant": str(collaborateur.role_id) if collaborateur.role_id else None,
        "droits_avant": textes(await droits_de(db, collaborateur.id)),
        "motif": entree.motif,
    }
    # Ses droits passent par le statut : un retrait ultérieur ne doit pas en faire renaître d'anciens.
    await remplacer_droits(db, collaborateur.id, set())
    collaborateur.super_admin = True
    collaborateur.role_id, collaborateur.sur_mesure = None, True
    collaborateur.version += 1
    journaliser(
        db, "super_admin_nomme", auteur.utilisateur, cible_type="collaborateur", cible_id=collaborateur.id,
        perimetre="national", details=details, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    await prevenir(collaborateur.email, messages.super_admin_nomme(collaborateur.prenom))
    return collaborateur


async def retirer(
    db: AsyncSession, auteur: Acces, collaborateur_id: UUID, entree: RetraitSuperAdminEntree, ip: str
) -> Collaborateur:
    droits = droits_valides(entree.droits)
    droits_role = await role_a_donner(db, entree.role_id, entree.role_version)
    await verrouiller_super_admins(db)
    await _auteur_toujours_super_admin(db, auteur)
    collaborateur = await charger(db, collaborateur_id, verrou=True)
    pas_soi_meme(auteur, collaborateur)
    await verifier_modifiable(db, collaborateur, entree.version)
    if not collaborateur.super_admin:
        raise Refus("Cette personne n'est pas super-administrateur.")
    await il_reste_un_super_admin(db, collaborateur)
    collaborateur.super_admin = False
    collaborateur.role_id = entree.role_id
    collaborateur.sur_mesure = droits_role != droits
    collaborateur.version += 1
    await remplacer_droits(db, collaborateur.id, droits)
    journaliser(
        db, "super_admin_retire", auteur.utilisateur, cible_type="collaborateur", cible_id=collaborateur.id,
        perimetre="national",
        details={"role": str(entree.role_id) if entree.role_id else None, "droits": textes(droits),
                 "motif": entree.motif}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    await prevenir(collaborateur.email, messages.super_admin_retire(collaborateur.prenom))
    return collaborateur
