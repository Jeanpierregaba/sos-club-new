"""Routes de la certification (spec 029) : « Ma certification » et le PDF du titulaire, puis la vérification
publique d'un numéro."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.certification import certificat_pdf, joueur, verification
from app.certification.models import PlaceReussie
from app.certification.schemas import AcquisCertification, CertificatJoueur, ChoixClub, MaCertification, Verification
from app.comptes.dependances import utilisateur_courant
from app.comptes.models import Utilisateur
from app.db import get_session
from app.quiz.dependances import Candidat
from app.quiz.models import PLACES

router = APIRouter(prefix="/certification", tags=["certification"])
router_public = APIRouter(prefix="/certificats", tags=["certification"])

Db = Annotated[AsyncSession, Depends(get_session)]
Connecte = Annotated[Utilisateur, Depends(utilisateur_courant)]
SANS_CACHE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


@router.get("")
async def ma_certification(db: Db, utilisateur: Candidat) -> MaCertification:
    resultat = await joueur.ma_certification(db, utilisateur)
    await db.commit()
    return resultat


# Ouverte à tout compte : qui n'a plus accès au parcours lit toujours ses propres badges et son certificat (spec 053).
@router.get("/acquis")
async def mes_acquis(db: Db, utilisateur: Connecte, response: Response) -> AcquisCertification:
    response.headers["Cache-Control"] = "no-store"
    return await joueur.acquis(db, utilisateur)


# RULES : un élève choisit de montrer son club à la vérification publique (caché par défaut).
# Ouvert à tout titulaire : un élève devenu non membre (spec 053) garde la main sur ce que son certificat montre.
@router.put("/club")
async def choisir_club(entree: ChoixClub, db: Db, utilisateur: Connecte) -> CertificatJoueur:
    resultat = await joueur.choisir_club(db, utilisateur, entree.afficher)
    if resultat is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tu n'as pas de certificat valide.")
    await db.commit()
    return resultat


# Réservé au titulaire : le PDF porte son nom complet. Tout compte connecté peut demander le sien (un encadreur
# dont la vérification a changé garde son certificat) ; aucun autre n'est jamais servi.
@router.get("/certificat.pdf", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
async def certificat(db: Db, utilisateur: Connecte) -> Response:
    trouve = await joueur.certificat_valide(db, utilisateur.id)
    if trouve is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tu n'as pas de certificat valide.")
    # Le parcours au jour de la délivrance : un certificat d'avant la spec 034 attestait 12 quiz, pas 20.
    nb_quiz = await db.scalar(
        select(func.count())
        .select_from(PlaceReussie)
        .where(PlaceReussie.utilisateur_id == trouve.utilisateur_id, PlaceReussie.reussie_le <= trouve.delivre_le)
    )
    return Response(
        certificat_pdf.generer(trouve, min(nb_quiz or PLACES, PLACES)),
        media_type="application/pdf",
        headers=SANS_CACHE
        | {"Content-Disposition": f'attachment; filename="certificat-genie-imhotep-{trouve.numero}.pdf"'},
    )


@router_public.get("/{numero}")
async def verifier(numero: str, db: Db, response: Response) -> Verification:
    resultat = await verification.verifier(db, numero)
    if resultat is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun certificat ne porte ce numéro.")
    response.headers.update(SANS_CACHE)
    return resultat
