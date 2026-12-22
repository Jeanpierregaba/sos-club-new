import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.double_auth import verifier_code
from app.comptes import effacement, oubli
from app.comptes.dependances import utilisateur_courant
from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.comptes.schemas import (
    CodeEntree,
    ConnexionEntree,
    DemandeLien,
    EffacementEntree,
    EtapeCode,
    EtapeConfirmation,
    EtatLien,
    JetonLien,
    Moi,
    MotDePasseEntree,
    NouveauMotDePasse,
    ReponseDemandeLien,
    SuppressionDemandee,
)
from app.comptes.service import (
    AccesTermine,
    CodeIncorrect,
    CompteInvalide,
    CompteSuspendu,
    EmailNonConfirme,
    EtapeInvalide,
    IdentifiantsIncorrects,
    MotDePasseIncorrect,
    TropDEssais,
    changer_mot_de_passe,
    cle_adresse,
    connecter,
    connecter_avec_code,
    deconnecter,
    duree_session,
)
from app.config import settings
from app.db import get_session
from app.validations import service as validations
from app.validations.models import Demandeur, TypeDemande

router = APIRouter(prefix="/comptes", tags=["comptes"])

Base = Annotated[AsyncSession, Depends(get_session)]


logger = logging.getLogger(__name__)

TROP_D_ESSAIS = "Trop d'essais. Réessaie dans 15 minutes."
# À la connexion, l'élève qui a oublié son mot de passe n'a souvent pas d'email : son encadrant le réinitialise.
TROP_D_ESSAIS_CONNEXION = (
    "Trop d'essais. Réessaie dans 15 minutes. Élève : si tu as oublié ton mot de passe, un encadrant de ton club "
    "peut le réinitialiser."
)
IDENTIFIANTS_INCORRECTS = "Identifiant ou mot de passe incorrect"
PSEUDONYME_SAISI = (
    "C'est le pseudonyme d'un élève : pour te connecter, tape ton identifiant de connexion, celui que tu as choisi à "
    "l'inscription."
)


def _poser_cookie(response: Response, utilisateur: Utilisateur, jeton: str) -> None:
    response.set_cookie(
        settings.cookie_session,
        jeton,
        max_age=int(duree_session(utilisateur.role).total_seconds()),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


@router.post("/connexion")
async def connexion(
    entree: ConnexionEntree, request: Request, response: Response, db: Base
) -> Moi | EtapeCode | EtapeConfirmation:
    adresse_ip = cle_adresse(request.client.host if request.client else None)
    try:
        resultat = await connecter(
            db, entree.identifiant, entree.mot_de_passe, adresse_ip, request.cookies.get(settings.cookie_session)
        )
    except TropDEssais:
        # Ici et non dans `_reserver_essai`, qui limite aussi d'autres actions (changement d'email).
        logger.info("Connexion refusée : trop_d_essais")
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TROP_D_ESSAIS_CONNEXION) from None
    except IdentifiantsIncorrects as refus:
        message = PSEUDONYME_SAISI if refus.cause == "pseudonyme" else IDENTIFIANTS_INCORRECTS
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, message) from None
    except CompteSuspendu:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Ce compte est suspendu. Contacte un encadrant ou l'équipe nationale."
        ) from None
    except AccesTermine:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ton accès à l'espace admin a pris fin.") from None
    except EmailNonConfirme as attente:
        from app.visiteurs.service import code_a_la_connexion

        visiteur = attente.utilisateur
        assert visiteur.email
        return EtapeConfirmation(email=visiteur.email, code_de_test=await code_a_la_connexion(db, visiteur))

    if resultat.jeton_etape:
        return EtapeCode(jeton=resultat.jeton_etape)
    assert resultat.jeton_session
    _poser_cookie(response, resultat.utilisateur, resultat.jeton_session)
    return Moi.model_validate(resultat.utilisateur)


@router.post("/connexion/code")
async def connexion_code(entree: CodeEntree, request: Request, response: Response, db: Base) -> Moi:
    adresse_ip = cle_adresse(request.client.host if request.client else None)
    try:
        resultat = await connecter_avec_code(
            db, entree.jeton, entree.code, adresse_ip, verifier_code, request.cookies.get(settings.cookie_session)
        )
    except EtapeInvalide:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Ce délai est dépassé. Reconnecte-toi.") from None
    except AccesTermine:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ton accès à l'espace admin a pris fin.") from None
    except TropDEssais:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TROP_D_ESSAIS) from None
    except CodeIncorrect:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Code incorrect.") from None

    assert resultat.jeton_session
    _poser_cookie(response, resultat.utilisateur, resultat.jeton_session)
    return Moi.model_validate(resultat.utilisateur)


@router.post("/deconnexion", status_code=status.HTTP_204_NO_CONTENT)
async def deconnexion(request: Request, response: Response, db: Base) -> None:
    jeton = request.cookies.get(settings.cookie_session)
    if jeton:
        await deconnecter(db, jeton)
    response.delete_cookie(settings.cookie_session, httponly=True, secure=settings.cookie_secure, samesite="lax")


@router.get("/moi")
async def moi(utilisateur: Annotated[Utilisateur, Depends(utilisateur_courant)], db: Base) -> Moi:
    demande = await validations.en_cours(db, TypeDemande.suppression, utilisateur.id)
    # Seule sa propre demande : celle de l'équipe ne se montre ni ne se retire dans son espace.
    propre = demande is not None and demande.par is Demandeur.soi
    return Moi.model_validate(utilisateur).model_copy(
        update={"suppression_demandee_le": demande.cree_le if demande and propre else None}
    )


@router.post("/mot-de-passe", status_code=status.HTTP_204_NO_CONTENT)
async def changer_mon_mot_de_passe(
    entree: MotDePasseEntree,
    request: Request,
    utilisateur: Annotated[Utilisateur, Depends(utilisateur_courant)],
    db: Base,
) -> None:
    jeton = request.cookies.get(settings.cookie_session, "")
    adresse_ip = cle_adresse(request.client.host if request.client else None)
    try:
        await changer_mot_de_passe(db, utilisateur, entree.actuel, entree.nouveau, jeton, adresse_ip)
    except MotDePasseIncorrect:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ton mot de passe actuel est incorrect.") from None
    except TropDEssais:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TROP_D_ESSAIS) from None
    except CompteInvalide as erreur:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erreur)) from None


# Effacement et opposition (spec 063) ---------------------------------------------------------------------------

Connecte = Annotated[Utilisateur, Depends(utilisateur_courant)]


def _ip(request: Request) -> str:
    return cle_adresse(request.client.host if request.client else None)


@router.post("/effacement")
async def demander_effacement(
    entree: EffacementEntree, request: Request, utilisateur: Connecte, db: Base
) -> SuppressionDemandee:
    """Spec 079 : la demande part à l'équipe ; validée, elle ouvre 30 jours pour changer d'avis."""
    try:
        resultat = await effacement.demander(db, utilisateur, entree.mot_de_passe, _ip(request))
    except Refus as refus:
        raise HTTPException(refus.statut, str(refus)) from None
    if isinstance(resultat, datetime):
        return SuppressionDemandee(effacement_prevu_le=resultat)
    return SuppressionDemandee(demandee_le=resultat.cree_le)


@router.delete("/effacement", status_code=status.HTTP_204_NO_CONTENT)
async def garder_mon_compte(request: Request, utilisateur: Connecte, db: Base) -> None:
    """Retire la demande en cours, ou garde le compte pendant le délai."""
    try:
        await effacement.annuler(db, utilisateur, _ip(request))
    except Refus as refus:
        raise HTTPException(refus.statut, str(refus)) from None


# Mot de passe oublié (spec 039) -------------------------------------------------------------------------------

REPONSE_LIEN = "Si cette adresse correspond à un compte, un lien vient d'y être envoyé."


@router.post("/mot-de-passe-oublie", status_code=status.HTTP_202_ACCEPTED)
async def mot_de_passe_oublie(
    entree: DemandeLien, request: Request, taches: BackgroundTasks, db: Base
) -> ReponseDemandeLien:
    """Toujours la même réponse : elle ne dit pas si un compte existe. L'e-mail part après la réponse."""
    adresse_ip = cle_adresse(request.client.host if request.client else None)
    try:
        envoi = await oubli.demander(db, entree.email, adresse_ip)
    except TropDEssais:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TROP_D_ESSAIS) from None
    if envoi is not None:
        taches.add_task(oubli.expedier, envoi)
    return ReponseDemandeLien(message=REPONSE_LIEN)


# Le jeton voyage dans le corps de la requête, jamais dans l'adresse : il finirait dans les journaux d'accès
# (comme l'activation, spec 015).
@router.post("/mot-de-passe-oublie/verification")
async def etat_du_lien(entree: JetonLien, response: Response, db: Base) -> EtatLien:
    response.headers["Cache-Control"] = "no-store"
    return EtatLien(valide=await oubli.lien_valide(db, entree.jeton))


@router.post("/mot-de-passe-oublie/choix", status_code=status.HTTP_204_NO_CONTENT)
async def choisir_mot_de_passe(entree: NouveauMotDePasse, request: Request, db: Base) -> None:
    adresse_ip = cle_adresse(request.client.host if request.client else None)
    try:
        await oubli.choisir(db, entree.jeton, entree.nouveau, adresse_ip)
    except oubli.LienInvalide:
        raise HTTPException(
            status.HTTP_410_GONE, "Ce lien a expiré ou a déjà servi. Demande un nouveau lien."
        ) from None
    except CompteInvalide as erreur:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erreur)) from None
