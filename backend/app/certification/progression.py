"""La progression dans le parcours Génie Imhotep (spec 029) : places réussies, badges et certificat.

`mettre_a_jour` délivre ce qui est dû à partir des places réussies. Elle est appelée à la fin d'une partie réussie
et à l'ouverture de « Ma certification » : un palier abaissé ou un compte réactivé sont ainsi rattrapés.

Aucun verrou n'est pris : chaque délivrance est une insertion qui ne fait rien si la ligne existe déjà (clés
primaires et index uniques), et le crédit de points ne suit qu'une insertion effective. Deux fins de partie
simultanées délivrent donc une seule fois ; elles insèrent dans le même ordre (badges par rang, puis certificat),
sans interblocage.
"""

import secrets
from datetime import datetime
from uuid import UUID, uuid7

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.certification import regles
from app.certification.models import BadgeObtenu, Certificat, EtatCertificat, PlaceReussie
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.eleves import statut
from app.notifications.service import notifier
from app.points import service as points
from app.points.bareme import (
    BADGE_ELEVE,
    CERTIFICATION_ELEVE,
    CERTIFICATION_ENCADREUR,
    QUIZ_CERTIFICATION_ELEVE,
    SAISON,
)
from app.points.models import MouvementPoints
from app.quiz import horloge
from app.quiz.dependances import peut_certifier
from app.quiz.models import PLACES, Quiz, TentativeQuiz

# Base 32 de Crockford : ni I, ni L, ni O, ni U, pour un numéro qui se recopie sans erreur.
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
LIEN = "/certification/parcours"


def nouveau_numero() -> str:
    """60 bits aléatoires : un numéro ne se devine pas et ne s'énumère pas."""
    blocs = ("".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3))
    return "GI-" + "-".join(blocs)


async def places_reussies(db: AsyncSession, utilisateur_id: UUID) -> set[int]:
    return set(
        (await db.scalars(select(PlaceReussie.place).where(PlaceReussie.utilisateur_id == utilisateur_id))).all()
    )


async def place_ouverte(db: AsyncSession, utilisateur_id: UUID, place: int) -> bool:
    """Une place s'ouvre quand toutes les précédentes sont réussies."""
    precedentes = await db.scalar(
        select(func.count())
        .select_from(PlaceReussie)
        .where(PlaceReussie.utilisateur_id == utilisateur_id, PlaceReussie.place < place)
    )
    return precedentes == place - 1


async def club_beneficiaire(db: AsyncSession, utilisateur: Utilisateur) -> UUID | None:
    """Le club qui reçoit la moitié des gains de l'élève (spec 034, ADR-0012) ; aucun pour un encadreur."""
    if utilisateur.role is not Role.eleve:
        return None
    return await points.club_beneficiaire(db, utilisateur.id)


async def enregistrer_reussite(
    db: AsyncSession, joueur: Utilisateur, quiz: Quiz, tentative: TentativeQuiz
) -> MouvementPoints | None:
    """Une partie réussie sur un quiz publié du parcours : la place est acquise (une fois), +50 pour un élève actif
    (spec 034), puis ce qui est dû est délivré. Renvoie le gain de la place."""
    assert quiz.place is not None
    # Spec 053 : une partie close après coup n'ouvre pas une place à un élève restreint ou sorti de son club.
    if not (await statut.droits(db, joueur)).gagne:
        return None
    # L'ordre est vérifié au lancement, et de nouveau ici : un quiz déplacé pendant une partie ne fait pas sauter
    # de place.
    if not await place_ouverte(db, joueur.id, quiz.place):
        return None
    acquise = await db.scalar(
        insert(PlaceReussie)
        .values(
            utilisateur_id=joueur.id,
            place=quiz.place,
            quiz_id=quiz.id,
            tentative_id=tentative.id,
            reussie_le=tentative.terminee_le or horloge.maintenant(),
        )
        .on_conflict_do_nothing()
        .returning(PlaceReussie.place)
    )
    gain = None
    if (
        acquise is not None
        and joueur.role is Role.eleve
        and joueur.statut is StatutCompte.actif
        and joueur.ancien_eleve_le is None
    ):
        gain = await points.crediter(
            db, QUIZ_CERTIFICATION_ELEVE, joueur.id, f"certification:place:{quiz.place}:{joueur.id}:{SAISON}"
        )
    await mettre_a_jour(db, joueur)
    return gain


async def mettre_a_jour(db: AsyncSession, joueur: Utilisateur) -> None:
    """Délivre les badges dont le palier est atteint et, les 20 places réussies, le certificat. Rien pour un compte
    qui ne peut pas jouer (suspendu, encadreur non vérifié) : il sera rattrapé à son retour."""
    if not await peut_certifier(db, joueur):
        return
    if joueur.role is Role.eleve and joueur.ancien_eleve_le is not None:
        # Un ancien élève (spec 034) garde ses places, ses badges et son certificat, mais n'en gagne plus.
        return
    reussies = len(await places_reussies(db, joueur.id))
    if reussies == 0:
        return
    maintenant = horloge.maintenant()
    club_id = await club_beneficiaire(db, joueur)
    eleve = joueur.role is Role.eleve and joueur.statut is StatutCompte.actif

    if eleve:
        # Spec 034 : le +50 d'une place acquise quand il n'a pas pu être versé (compte suspendu, action désactivée)
        # se rattrape ici ; la clé du registre le garde unique.
        cles = {f"certification:place:{place}:{joueur.id}:{SAISON}" for place in await places_reussies(db, joueur.id)}
        deja = set(await db.scalars(select(MouvementPoints.cle).where(MouvementPoints.cle.in_(cles))))
        for cle in sorted(cles - deja):
            await points.crediter(db, QUIZ_CERTIFICATION_ELEVE, joueur.id, cle)

    en_cours = await regles.en_cours(db)
    obtenus = set((await db.scalars(select(BadgeObtenu.rang).where(BadgeObtenu.utilisateur_id == joueur.id))).all())
    for rang, (nom, palier) in enumerate(zip(en_cours.noms, en_cours.paliers, strict=True), start=1):
        if rang in obtenus or reussies < palier:
            continue
        badge = await db.scalar(
            insert(BadgeObtenu)
            .values(
                utilisateur_id=joueur.id,
                rang=rang,
                nom=nom,
                palier=palier,
                regles_version=en_cours.version,
                club_id=club_id,
                obtenu_le=maintenant,
            )
            .on_conflict_do_nothing()
            .returning(BadgeObtenu)
        )
        if badge is None:
            continue
        message = f"Tu as réussi {palier} quiz du parcours Génie Imhotep."
        if eleve:
            gain = await points.crediter(db, BADGE_ELEVE, joueur.id, f"badge:{rang}:{joueur.id}:{SAISON}")
            if gain is not None:
                badge.mouvement_id = gain.id
                message += f" +{gain.montant} points."
        notifier(db, joueur.id, "certification_badge", f"Badge {nom} obtenu", message, LIEN)

    if reussies >= PLACES:
        await _delivrer_certificat(db, joueur, club_id, maintenant)
    await db.flush()


async def _delivrer_certificat(
    db: AsyncSession, joueur: Utilisateur, club_id: UUID | None, maintenant: datetime
) -> None:
    certificat = await db.scalar(
        insert(Certificat)
        .values(
            id=uuid7(),
            numero=nouveau_numero(),
            utilisateur_id=joueur.id,
            role=joueur.role.value,
            titulaire_prenom=joueur.prenom,
            titulaire_nom=joueur.nom,
            etat=EtatCertificat.valide,
            delivre_le=maintenant,
            club_id=club_id,
        )
        # Déjà délivré une fois (même révoqué depuis) : rien de plus. Seule une réémission en crée un autre.
        .on_conflict_do_nothing()
        .returning(Certificat)
    )
    if certificat is None:
        return
    action = CERTIFICATION_ELEVE if joueur.role is Role.eleve else CERTIFICATION_ENCADREUR
    gain = await points.crediter(db, action, joueur.id, f"certification:{joueur.id}:{SAISON}")
    message = f"Ton certificat porte le numéro {certificat.numero}."
    if gain is not None:
        certificat.mouvement_id = gain.id
        message += f" +{gain.montant} points."
    notifier(db, joueur.id, "certification_certificat", "Certificat Génie Imhotep obtenu", message, LIEN)
