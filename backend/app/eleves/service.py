"""Inscription d'un élève et son espace (spec 017).

L'inscription est une seule transaction : compte, profil, établissement proposé, points de bienvenue et session.
Si une étape échoue, rien n'est écrit. Seule la limite par adresse est validée à part, avant tout le reste.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.admin.journal import journaliser
from app.comptes.inscription import (
    InscriptionsFermees,
    Refus,
    etablissement_actif,
    etablissement_rattache,
    flush,
    limiter,
    proposer,
)
from app.comptes.models import Role, Utilisateur
from app.comptes.service import (
    CompteInvalide,
    DejaPris,
    TropDEssais,
    _reserver_essai,
    _valider_email,
    empreinte,
    preparer_utilisateur,
)
from app.comptes.service import normaliser as normaliser_identifiant
from app.config import settings
from app.eleves import fiche, pseudonyme, statut
from app.eleves.models import Eleve
from app.eleves.schemas import EspaceEleve, InscriptionEntree, ProfilModification
from app.points import service as points
from app.points.bareme import BIENVENUE_ELEVE
from app.referentiel.models import StatutEtablissement
from app.validations import service as validations
from app.validations.models import TypeDemande

MESSAGE_VERSION = "Ton profil a été modifié entre-temps : recharge la page."


class PasUnEleve(Exception):
    pass


async def inscrire(db: AsyncSession, entree: InscriptionEntree, adresse_ip: str) -> Utilisateur:
    """Prépare toute l'inscription sans la valider : la session ouverte ensuite valide le tout."""
    if not settings.inscriptions_actives:
        raise InscriptionsFermees
    await limiter(db, adresse_ip)

    try:
        affiche = pseudonyme.valider(entree.pseudonyme)
    except pseudonyme.PseudonymeInvalide as erreur:
        raise Refus(str(erreur)) from None
    cle = pseudonyme.cle(affiche)
    if cle == pseudonyme.cle(normaliser_identifiant(entree.identifiant)):
        raise Refus("Ton pseudonyme doit être différent de ton identifiant : l'identifiant reste secret.")
    if pseudonyme.contient_le_nom(affiche, entree.prenom, entree.nom):
        raise Refus("Ton pseudonyme ne doit pas contenir ton prénom et ton nom : ils restent privés.")
    if await db.scalar(select(Eleve.utilisateur_id).where(Eleve.pseudonyme_normalise == cle)):
        raise Refus("Ce pseudonyme est déjà pris.", 409)

    if entree.etablissement_id:
        etablissement = await etablissement_actif(db, entree.etablissement_id)
    else:
        assert entree.proposition
        etablissement = await proposer(db, entree.proposition.iesg_id, entree.proposition.nom)

    try:
        utilisateur = await preparer_utilisateur(
            db, Role.eleve, entree.identifiant, entree.prenom, entree.nom, entree.mot_de_passe, entree.email
        )
    except DejaPris as erreur:
        raise Refus(str(erreur), 409) from None
    except CompteInvalide as erreur:
        raise Refus(str(erreur)) from None
    utilisateur.consentement_le = datetime.now(UTC)
    await flush(db)

    db.add(
        Eleve(
            utilisateur_id=utilisateur.id,
            pseudonyme=affiche,
            pseudonyme_normalise=cle,
            classe=entree.classe,
            etablissement_id=etablissement.id,
            charte_version=settings.version_charte,
        )
    )
    await flush(db)
    # Spec 033 : l'élève est affilié « à confirmer » au club de son établissement.
    from app.clubs.affiliations import affilier_eleve

    await affilier_eleve(db, utilisateur.id, etablissement.id)
    # Spec 040 : la carte membre, « Non affilié » tant que l'affiliation n'est pas confirmée.
    from app.cartes.models import TypeCarte
    from app.cartes.service import delivrer

    await delivrer(db, utilisateur.id, TypeCarte.membre)
    await fiche.enregistrer_a_linscription(db, utilisateur.id, entree.fiche)
    await points.crediter(db, BIENVENUE_ELEVE, utilisateur.id, f"bienvenue:{utilisateur.id}")
    journaliser(
        db, "inscription_eleve", utilisateur, cible_type="utilisateur", cible_id=utilisateur.id,
        details={"etablissement_id": str(etablissement.id),
                 "etablissement_propose": etablissement.statut == StatutEtablissement.propose},
        adresse_ip=adresse_ip,
    )  # fmt: skip
    return utilisateur


# Espace de l'élève -------------------------------------------------------------------------------------------


async def _profil(db: AsyncSession, utilisateur: Utilisateur, *, verrouiller: bool = False) -> Eleve:
    if utilisateur.role is not Role.eleve:
        raise PasUnEleve
    eleve = await db.get(Eleve, utilisateur.id, with_for_update=verrouiller)
    if eleve is None:
        raise PasUnEleve
    return eleve


async def espace(db: AsyncSession, utilisateur: Utilisateur) -> EspaceEleve:
    eleve = await _profil(db, utilisateur)
    from app.clubs.adhesions import mon_adhesion
    from app.clubs.service import club_lie

    droits = await statut.droits(db, utilisateur)
    changement = await validations.en_cours(db, TypeDemande.changement_etablissement, utilisateur.id)
    return EspaceEleve(
        pseudonyme=eleve.pseudonyme,
        classe=eleve.classe,
        email=utilisateur.email,
        etablissement=await etablissement_rattache(db, eleve.etablissement_id),
        version=eleve.version,
        points=await points.resume(db, utilisateur.id, 20),
        club=await club_lie(db, utilisateur),
        adhesion=await mon_adhesion(db, utilisateur),
        fiche_complete=await fiche.est_complete(db, utilisateur.id),
        fiche_avant_le=droits.fiche_avant_le,
        restreint=droits.restreint,
        membre=droits.membre,
        etablissement_demande=(
            await etablissement_rattache(db, changement.etablissement_id)
            if changement is not None and changement.etablissement_id is not None
            else None
        ),
    )


async def modifier_profil(
    db: AsyncSession, utilisateur: Utilisateur, entree: ProfilModification, adresse_ip: str
) -> EspaceEleve:
    if "email" in entree.model_fields_set and (entree.email or None) != utilisateur.email:
        # Chaque essai compte, accepté ou non : « Cet email est déjà pris » ne doit pas servir à repérer les comptes.
        # Validé à part, avant le verrou du profil.
        try:
            await _reserver_essai(db, empreinte(f"email:{utilisateur.identifiant}"), adresse_ip)
        except TropDEssais:
            raise Refus("Trop de changements d'email. Réessaie dans 15 minutes.", 429) from None
    eleve = await _profil(db, utilisateur, verrouiller=True)
    if eleve.version != entree.version:
        raise Refus(MESSAGE_VERSION, 409)
    avant: dict[str, str | None] = {}
    apres: dict[str, str | None] = {}
    if entree.classe and entree.classe != eleve.classe:
        avant["classe"], apres["classe"] = eleve.classe.value, entree.classe.value
        eleve.classe = entree.classe
    demande_ouverte = False
    if entree.etablissement_id == eleve.etablissement_id and (
        changement := await validations.en_cours(db, TypeDemande.changement_etablissement, utilisateur.id)
    ):
        # Revenu à son établissement : la demande en cours n'a plus d'objet.
        await validations.retirer(db, changement, utilisateur, adresse_ip)
        demande_ouverte = True
    if entree.etablissement_id and entree.etablissement_id != eleve.etablissement_id:
        await etablissement_actif(db, entree.etablissement_id)
        # Spec 033 : un président passe d'abord la main ; l'affiliation suit le nouvel établissement, à confirmer.
        from app.clubs.affiliations import changer_etablissement_eleve, demander_changement

        # Spec 079 : membre confirmé d'un club, l'élève garde l'ancien établissement jusqu'à la validation ; ses
        # autres changements s'enregistrent tout de suite.
        if await demander_changement(db, utilisateur, entree.etablissement_id):
            demande_ouverte = True
        else:
            await changer_etablissement_eleve(db, utilisateur, entree.etablissement_id, adresse_ip)
            avant["etablissement_id"] = str(eleve.etablissement_id)
            apres["etablissement_id"] = str(entree.etablissement_id)
            eleve.etablissement_id = entree.etablissement_id
    if "email" in entree.model_fields_set:
        try:
            email = _valider_email(entree.email, Role.eleve)
        except CompteInvalide as erreur:
            raise Refus(str(erreur)) from None
        if email != utilisateur.email:
            if email and await db.scalar(select(Utilisateur.id).where(Utilisateur.email == email)):
                raise Refus("Cet email est déjà pris.", 409)
            utilisateur.email = email
            # L'adresse elle-même n'entre pas au journal.
            avant["email"], apres["email"] = "ancien", "nouveau" if email else None
    if apres:
        # Le verrou optimiste ne voit que les colonnes du profil : l'email seul doit aussi faire monter la version.
        eleve.modifie_le = datetime.now(UTC)
        try:
            await flush(db)
        except StaleDataError:
            await db.rollback()
            raise Refus(MESSAGE_VERSION, 409) from None
        journaliser(
            db, "profil_eleve_modifie", utilisateur, cible_type="utilisateur", cible_id=utilisateur.id,
            details={"avant": avant, "apres": apres}, adresse_ip=adresse_ip,
        )  # fmt: skip
        await db.commit()
    elif demande_ouverte:
        await db.commit()
    return await espace(db, utilisateur)
