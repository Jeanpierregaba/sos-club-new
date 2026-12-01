"""La partie de quiz, arbitrée par le serveur (spec 027, ADR-0004).

Le serveur tire les questions au lancement, puis envoie une question à la fois : une question n'est « envoyée »
(heure enregistrée) qu'au moment où elle part vers le joueur, et son délai court à partir de là. Une réponse
compte si elle arrive dans le temps affiché plus la tolérance ; sinon la question est ratée. Rien n'envoie la bonne
réponse d'avance : pour un quiz des jeux seulement (ADR-0004, amendement du 2026-11-10), une question est corrigée
une fois tranchée, et le résultat récapitule les erreurs ; la certification ne montre que le score.

Chaque opération verrouille la tentative : deux réponses simultanées, ou deux fins, ne comptent qu'une fois.
"""

import random
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.certification import progression
from app.comptes.models import Role, Utilisateur
from app.eleves import statut
from app.jeux import progression as jeux_progression
from app.points.models import MouvementPoints
from app.quiz import horloge, parametres, vies
from app.quiz.models import (
    PARCOURS_CERTIFICATION,
    PARCOURS_JEUX,
    EtatQuiz,
    EtatTentative,
    ParametresQuiz,
    QuestionQuiz,
    Quiz,
    ReponseQuiz,
    TentativeQuiz,
)
from app.quiz.schemas import (
    CorrectionReponse,
    ErreurPartie,
    EtatPartie,
    ListeQuiz,
    QuestionJoueur,
    QuizJoueur,
    ResultatPartie,
)

# Une tentative sans activité pendant ce temps est close avec le score acquis.
INACTIVITE = timedelta(minutes=10)
# Un essai de l'équipe abandonné en cours de route est effacé au lancement d'un essai suivant, au bout d'un jour.
ESSAI_OUBLIE = timedelta(days=1)
# Quiz des jeux : le site montre la correction pendant cette pause (DUREE_RETOUR_MS de PartieQuiz.tsx), puis la
# question suivante, dont le chrono ne démarre qu'à la fin de la pause.
PAUSE_CORRECTION = timedelta(milliseconds=1200)
_hasard = random.SystemRandom()


class Introuvable(Exception):
    """Quiz non publié, tentative d'un autre joueur, ou question qui n'est pas la question en cours."""


class PlafondAtteint(Exception):
    pass


class PlusDeVies(Exception):
    """Spec 048 : le joueur a perdu ses vies du jour."""


class NonMembre(Exception):
    """Spec 053 : la certification est réservée aux membres des clubs."""


class LimiteSansClub(Exception):
    """Spec 053 : un élève non membre a joué ses 3 quiz."""


class ReserveCertification(Exception):
    pass


class PlaceVerrouillee(Exception):
    """Certification (spec 029) : la place précédente n'est pas encore réussie."""


class ChoixInvalide(Exception):
    pass


class QuizIncomplet(Exception):
    """La réserve active compte moins de questions que le paramètre en cours."""


def _ms(duree: timedelta) -> int:
    return round(duree.total_seconds() * 1000)


def _delai(p: ParametresQuiz) -> timedelta:
    return timedelta(milliseconds=p.temps_ms + p.tolerance_ms)


def cle_points(quiz_id: UUID, joueur_id: UUID) -> str:
    return f"quiz:{quiz_id}:{joueur_id}"


# Lancer -------------------------------------------------------------------------------------------------------


async def lancer(db: AsyncSession, joueur: Utilisateur, quiz_id: UUID, *, essai: bool = False) -> EtatPartie:
    """Tire les questions et envoie la première. Un essai (mode test d'un collaborateur) accepte un quiz non
    publié, n'entre pas dans le plafond et remplace l'essai précédent du collaborateur."""
    # FOR SHARE : la réserve ne change pas pendant le tirage (une modification de question attend), et une
    # dépublication en cours est vue.
    quiz = await db.scalar(
        select(Quiz).where(Quiz.id == quiz_id).with_for_update(read=True).execution_options(populate_existing=True)
    )
    if quiz is None or (not essai and quiz.etat is not EtatQuiz.publie):
        raise Introuvable
    _reserver_aux_eleves(joueur, quiz, essai)
    # Sérialise les lancements d'un même joueur : le plafond et la tentative en cours restent exacts.
    await _verrouiller_joueur(db, joueur)
    membre = essai or (await statut.droits(db, joueur)).membre
    if quiz.parcours == PARCOURS_CERTIFICATION and not membre:
        raise NonMembre
    if not membre and await statut.quiz_restants(db, joueur.id, sauf=quiz.id) <= 0:
        raise LimiteSansClub
    maintenant = horloge.maintenant()
    p = await parametres.en_cours(db, quiz.parcours)
    if not essai and quiz.place is not None and not await progression.place_ouverte(db, joueur.id, quiz.place):
        raise PlaceVerrouillee

    if essai:
        # L'essai précédent du collaborateur, puis les essais abandonnés depuis plus d'un jour par d'autres : ceux
        # qu'un autre lancement est en train d'effacer sont sautés (SKIP LOCKED), sans attente ni interblocage.
        await db.execute(delete(TentativeQuiz).where(TentativeQuiz.essai, TentativeQuiz.joueur_id == joueur.id))
        oublies = (
            await db.scalars(
                select(TentativeQuiz.id)
                .where(TentativeQuiz.essai, TentativeQuiz.commencee_le < maintenant - ESSAI_OUBLIE)
                .with_for_update(skip_locked=True)
            )
        ).all()
        if oublies:
            await db.execute(delete(TentativeQuiz).where(TentativeQuiz.id.in_(oublies)))
    else:
        precedente = await db.scalar(
            select(TentativeQuiz)
            .where(
                TentativeQuiz.quiz_id == quiz.id,
                TentativeQuiz.joueur_id == joueur.id,
                TentativeQuiz.etat == EtatTentative.en_cours,
                TentativeQuiz.essai.is_(False),
            )
            .with_for_update()
        )
        if precedente is not None:
            await _terminer(db, precedente, joueur, quiz, await _parametres_de(db, precedente), maintenant)
        du_jour = await db.scalar(
            select(func.count())
            .select_from(TentativeQuiz)
            .where(
                TentativeQuiz.quiz_id == quiz.id,
                TentativeQuiz.joueur_id == joueur.id,
                TentativeQuiz.jour == maintenant.date(),
                TentativeQuiz.essai.is_(False),
            )
        )
        if p.tentatives_par_jour is not None and (du_jour or 0) >= p.tentatives_par_jour:
            raise PlafondAtteint
        if vies.concerne(joueur):
            # Spec 048 : les parties abandonnées d'abord closes (leur vie est perdue ou rendue), puis le compte des
            # vies, sous le verrou du joueur : deux lancements simultanés ne passent pas avec une seule vie.
            await clore_abandonnees(db, joueur)
            if (await vies.du_jour(db, joueur.id, maintenant.date())).restantes == 0:
                raise PlusDeVies

    reserve = list(
        (
            await db.scalars(
                select(QuestionQuiz)
                .where(QuestionQuiz.quiz_id == quiz.id, QuestionQuiz.active)
                .order_by(QuestionQuiz.ordre)
            )
        ).all()
    )
    if len(reserve) < p.nb_questions:
        raise QuizIncomplet

    tentative = TentativeQuiz(
        quiz_id=quiz.id,
        joueur_id=joueur.id,
        parametres_id=p.id,
        essai=essai,
        etat=EtatTentative.en_cours,
        jour=maintenant.date(),
        commencee_le=maintenant,
        derniere_activite=maintenant,
    )
    db.add(tentative)
    await db.flush()
    for rang, question in enumerate(_hasard.sample(reserve, p.nb_questions), start=1):
        ordre = list(range(len(question.choix)))
        _hasard.shuffle(ordre)
        db.add(
            ReponseQuiz(
                tentative_id=tentative.id,
                rang=rang,
                question_id=question.id,
                ordre_choix=ordre,
                envoyee_le=maintenant if rang == 1 else None,
            )
        )
    await db.flush()
    return await _etat(db, tentative, quiz, p, maintenant)


# Reprendre et répondre ------------------------------------------------------------------------------------------


async def etat(db: AsyncSession, joueur: Utilisateur, tentative_id: UUID | str, *, essai: bool = False) -> EtatPartie:
    """L'état courant (reprise après une coupure ou un rechargement) : la question en cours garde son heure
    d'envoi d'origine ; expirée, elle est ratée et la suivante part."""
    tentative = await _charger(db, joueur, tentative_id, essai)
    quiz, p, maintenant = await _contexte(db, tentative)
    await _exiger_membre(db, joueur, quiz, essai)
    expiree = await _avancer(db, tentative, joueur, quiz, p, maintenant)
    return await _finir_reponse(db, tentative, quiz, p, maintenant, corrigee=expiree)


async def repondre(
    db: AsyncSession, joueur: Utilisateur, tentative_id: UUID | str, rang: int, choix: int, *, essai: bool = False
) -> EtatPartie:
    tentative = await _charger(db, joueur, tentative_id, essai)
    quiz, p, maintenant = await _contexte(db, tentative)
    await _exiger_membre(db, joueur, quiz, essai)
    if tentative.etat is EtatTentative.en_cours and maintenant - tentative.derniere_activite > INACTIVITE:
        await _terminer(db, tentative, joueur, quiz, p, maintenant)

    ligne = await db.scalar(
        select(ReponseQuiz).where(ReponseQuiz.tentative_id == tentative.id, ReponseQuiz.rang == rang)
    )
    if ligne is None or ligne.envoyee_le is None:
        raise Introuvable
    if ligne.correcte is not None or tentative.etat is EtatTentative.terminee:
        # Double envoi, ou réponse arrivée après la fin : rien ne change, le joueur reçoit l'état courant.
        await _avancer(db, tentative, joueur, quiz, p, maintenant)
        return await _finir_reponse(db, tentative, quiz, p, maintenant, corrigee=ligne)
    if choix >= len(ligne.ordre_choix):
        raise ChoixInvalide

    ligne.repondue_le = maintenant
    if maintenant <= ligne.envoyee_le + _delai(p):
        question = await db.get(QuestionQuiz, ligne.question_id)
        assert question is not None
        ligne.choix = ligne.ordre_choix[choix]
        ligne.correcte = ligne.choix == question.bonne_reponse
    else:
        ligne.correcte = False
    tentative.derniere_activite = maintenant
    if not ligne.correcte and p.arret_premiere_erreur:
        # Certification (spec 034) : la première erreur arrête la tentative ; la suivante repart de la question 1.
        await _terminer(db, tentative, joueur, quiz, p, maintenant)
    else:
        await _envoyer_suivante(db, tentative, joueur, quiz, p, maintenant)
    return await _finir_reponse(db, tentative, quiz, p, maintenant, corrigee=ligne)


# Liste des quiz ---------------------------------------------------------------------------------------------------


async def liste(db: AsyncSession, joueur: Utilisateur, axe: str | None = None) -> ListeQuiz:
    await clore_abandonnees(db, joueur)
    p = await parametres.en_cours(db)
    requete = select(Quiz).where(Quiz.etat == EtatQuiz.publie, Quiz.parcours == PARCOURS_JEUX)
    if axe:
        requete = requete.where(Quiz.axe_code == axe)
    tous = (await db.scalars(requete.order_by(Quiz.publie_le.desc(), Quiz.titre))).all()

    les_siennes = (TentativeQuiz.joueur_id == joueur.id, TentativeQuiz.essai.is_(False))
    resultats = {
        quiz_id: (bool(reussi), meilleur)
        for quiz_id, reussi, meilleur in await db.execute(
            select(TentativeQuiz.quiz_id, func.bool_or(TentativeQuiz.reussie), func.max(TentativeQuiz.score))
            .where(*les_siennes, TentativeQuiz.etat == EtatTentative.terminee)
            .group_by(TentativeQuiz.quiz_id)
        )
    }
    du_jour = dict(
        (
            await db.execute(
                select(TentativeQuiz.quiz_id, func.count())
                .where(*les_siennes, TentativeQuiz.jour == horloge.maintenant().date())
                .group_by(TentativeQuiz.quiz_id)
            )
        ).all()
    )
    en_cours = dict(
        (
            await db.execute(
                select(TentativeQuiz.quiz_id, TentativeQuiz.id).where(
                    *les_siennes, TentativeQuiz.etat == EtatTentative.en_cours
                )
            )
        ).all()
    )
    return ListeQuiz(
        nb_questions=p.nb_questions,
        seuil=p.seuil,
        vies=await vies.resume(db, joueur, horloge.maintenant().date()),
        quiz_restants=await statut.restants_affiches(db, joueur),
        quiz=[
            QuizJoueur(
                id=q.id,
                titre=q.titre,
                description=q.description,
                axe_code=q.axe_code,
                contenu_de_test=q.contenu_de_test,
                publie_le=q.publie_le,
                reussi=resultats.get(q.id, (False, None))[0],
                meilleur_score=resultats.get(q.id, (False, None))[1],
                tentatives_restantes=(
                    None if p.tentatives_par_jour is None else max(0, p.tentatives_par_jour - du_jour.get(q.id, 0))
                ),
                tentative_en_cours=en_cours.get(q.id),
            )
            for q in tous
        ],
    )


# Interne ----------------------------------------------------------------------------------------------------------


async def _verrouiller_joueur(db: AsyncSession, joueur: Utilisateur) -> None:
    """Sérialise les opérations d'un joueur sur ses tentatives (lancement, clôture des abandons), toujours dans
    le même ordre : le compte d'abord, puis les tentatives. FOR NO KEY UPDATE ne bloque pas les écritures qui
    référencent le compte (crédit de points d'une autre partie), d'où aucun interblocage."""
    await db.execute(select(Utilisateur.id).where(Utilisateur.id == joueur.id).with_for_update(key_share=True))


def _reserver_aux_eleves(joueur: Utilisateur, quiz: Quiz, essai: bool) -> None:
    """Spec 057 : seuls les élèves passent la certification. Un collaborateur l'essaie depuis l'espace admin."""
    if quiz.parcours == PARCOURS_CERTIFICATION and not essai and joueur.role is not Role.eleve:
        raise ReserveCertification


async def _exiger_membre(db: AsyncSession, joueur: Utilisateur, quiz: Quiz, essai: bool) -> None:
    """Une partie de certification ne continue pas si l'adhésion a pris fin. Une partie des jeux, si."""
    _reserver_aux_eleves(joueur, quiz, essai)
    if not essai and quiz.parcours == PARCOURS_CERTIFICATION and not (await statut.droits(db, joueur)).membre:
        raise NonMembre


async def clore_abandonnees(db: AsyncSession, joueur: Utilisateur) -> None:
    """Une partie quittée sans y revenir est close avec son score dès que le joueur revoit la liste : une
    réussite acquise rapporte ses points sans qu'il ait à relancer le quiz."""
    maintenant = horloge.maintenant()
    abandon = TentativeQuiz.derniere_activite < maintenant - INACTIVITE
    filtre = (
        TentativeQuiz.joueur_id == joueur.id,
        TentativeQuiz.essai.is_(False),
        TentativeQuiz.etat == EtatTentative.en_cours,
        abandon,
    )
    if not await db.scalar(select(exists().where(*filtre))):
        return
    await _verrouiller_joueur(db, joueur)
    for tentative in (await db.scalars(select(TentativeQuiz).where(*filtre).with_for_update())).all():
        quiz, p, _ = await _contexte(db, tentative)
        await _terminer(db, tentative, joueur, quiz, p, maintenant)


async def _charger(db: AsyncSession, joueur: Utilisateur, tentative_id: UUID | str, essai: bool) -> TentativeQuiz:
    try:
        identifiant = UUID(str(tentative_id))
    except ValueError:
        raise Introuvable from None
    tentative = await db.scalar(
        select(TentativeQuiz)
        .where(TentativeQuiz.id == identifiant, TentativeQuiz.joueur_id == joueur.id, TentativeQuiz.essai.is_(essai))
        .with_for_update()
    )
    if tentative is None:
        raise Introuvable
    return tentative


async def _parametres_de(db: AsyncSession, tentative: TentativeQuiz) -> ParametresQuiz:
    p = await db.get(ParametresQuiz, tentative.parametres_id)
    assert p is not None
    return p


async def _contexte(db: AsyncSession, tentative: TentativeQuiz) -> tuple[Quiz, ParametresQuiz, datetime]:
    quiz = await db.get(Quiz, tentative.quiz_id)
    assert quiz is not None
    return quiz, await _parametres_de(db, tentative), horloge.maintenant()


async def _lignes(db: AsyncSession, tentative: TentativeQuiz) -> list[ReponseQuiz]:
    return list(
        (
            await db.scalars(
                select(ReponseQuiz).where(ReponseQuiz.tentative_id == tentative.id).order_by(ReponseQuiz.rang)
            )
        ).all()
    )


async def _courante(db: AsyncSession, tentative: TentativeQuiz) -> ReponseQuiz | None:
    return next((ligne for ligne in await _lignes(db, tentative) if ligne.correcte is None), None)


async def _avancer(
    db: AsyncSession, tentative: TentativeQuiz, joueur: Utilisateur, quiz: Quiz, p: ParametresQuiz, maintenant: datetime
) -> ReponseQuiz | None:
    """Applique le temps écoulé : clôture après une longue inactivité, question expirée comptée ratée. Renvoie la
    question qui vient d'expirer, pour que le joueur en voie la correction."""
    if tentative.etat is EtatTentative.terminee:
        return None
    if maintenant - tentative.derniere_activite > INACTIVITE:
        await _terminer(db, tentative, joueur, quiz, p, maintenant)
        return None
    courante = await _courante(db, tentative)
    if courante is not None and courante.envoyee_le is not None and maintenant > courante.envoyee_le + _delai(p):
        courante.correcte = False
        tentative.derniere_activite = maintenant
        if p.arret_premiere_erreur:
            await _terminer(db, tentative, joueur, quiz, p, maintenant)
        else:
            await _envoyer_suivante(db, tentative, joueur, quiz, p, maintenant)
        return courante
    return None


async def _envoyer_suivante(
    db: AsyncSession, tentative: TentativeQuiz, joueur: Utilisateur, quiz: Quiz, p: ParametresQuiz, maintenant: datetime
) -> None:
    suivante = await _courante(db, tentative)
    if suivante is None:
        await _terminer(db, tentative, joueur, quiz, p, maintenant)
    elif suivante.envoyee_le is None:
        # La pause de correction des jeux ne mange pas le temps de la question suivante.
        suivante.envoyee_le = maintenant + (PAUSE_CORRECTION if quiz.parcours == PARCOURS_JEUX else timedelta(0))


async def _terminer(
    db: AsyncSession, tentative: TentativeQuiz, joueur: Utilisateur, quiz: Quiz, p: ParametresQuiz, maintenant: datetime
) -> None:
    """Les questions non tranchées sont ratées ; la réussite se calcule sur le seuil de la version de la tentative.
    Seule la première réussite d'un élève actif, sur un quiz de jeux toujours publié, rapporte des points ; une
    réussite sur un quiz de certification fait avancer le parcours (spec 029)."""
    lignes = await _lignes(db, tentative)
    for ligne in lignes:
        if ligne.correcte is None:
            ligne.correcte = False
    tentative.score = sum(1 for ligne in lignes if ligne.correcte)
    tentative.reussie = tentative.score >= p.seuil
    tentative.etat = EtatTentative.terminee
    tentative.terminee_le = maintenant
    if (
        not tentative.essai
        and tentative.reussie
        and quiz.etat is EtatQuiz.publie
        and quiz.parcours == PARCOURS_CERTIFICATION
    ):
        mouvement = await progression.enregistrer_reussite(db, joueur, quiz, tentative)
        if mouvement is not None:
            tentative.mouvement_id = mouvement.id
    elif (
        not tentative.essai
        and tentative.reussie
        and quiz.etat is EtatQuiz.publie
        and jeux_progression.recompense(joueur)
    ):
        # Spec 034 : le montant du niveau du quiz, puis l'étoile du niveau. La clé unique du registre garantit un seul
        # crédit par élève et par quiz, quelle que soit la tentative.
        mouvement = await jeux_progression.apres_reussite(db, joueur, quiz, cle_points(quiz.id, joueur.id))
        if mouvement is not None:
            tentative.mouvement_id = mouvement.id
    await db.flush()


async def _etat(
    db: AsyncSession, tentative: TentativeQuiz, quiz: Quiz, p: ParametresQuiz, maintenant: datetime
) -> EtatPartie:
    question = None
    resultat = None
    if tentative.etat is EtatTentative.terminee:
        gain = await db.get(MouvementPoints, tentative.mouvement_id) if tentative.mouvement_id else None
        joueur = await db.get_one(Utilisateur, tentative.joueur_id)
        resultat = ResultatPartie(
            score=tentative.score or 0,
            total=p.nb_questions,
            seuil=p.seuil,
            reussie=bool(tentative.reussie),
            points=gain.montant if gain else 0,
            sans_club=not (await statut.droits(db, joueur)).membre,
            erreurs=await _erreurs(db, tentative) if quiz.parcours == PARCOURS_JEUX else None,
        )
    else:
        courante = await _courante(db, tentative)
        assert courante is not None and courante.envoyee_le is not None
        source = await db.get(QuestionQuiz, courante.question_id)
        assert source is not None
        restant = courante.envoyee_le + timedelta(milliseconds=p.temps_ms) - maintenant
        question = QuestionJoueur(
            rang=courante.rang,
            enonce=source.enonce,
            choix=[source.choix[i] for i in courante.ordre_choix],
            temps_ms=p.temps_ms,
            # Pendant la pause de correction, le chrono n'a pas encore démarré : le temps reste plein.
            restant_ms=min(p.temps_ms, max(0, _ms(restant))),
        )
    vies_restantes = None
    if tentative.etat is EtatTentative.terminee and not tentative.essai:
        joueur = await db.get(Utilisateur, tentative.joueur_id)
        resume = await vies.resume(db, joueur, maintenant.date()) if joueur else None
        vies_restantes = resume.restantes if resume else None
    return EtatPartie(
        tentative_id=tentative.id,
        quiz_id=quiz.id,
        titre=quiz.titre,
        total=p.nb_questions,
        question=question,
        resultat=resultat,
        vies_restantes=vies_restantes,
    )


async def _correction(db: AsyncSession, ligne: ReponseQuiz) -> CorrectionReponse:
    """La correction d'une question tranchée, dans l'ordre des choix affiché au joueur."""
    question = await db.get(QuestionQuiz, ligne.question_id)
    assert question is not None and ligne.correcte is not None
    return CorrectionReponse(
        rang=ligne.rang,
        juste=ligne.correcte,
        choix_joueur=ligne.ordre_choix.index(ligne.choix) if ligne.choix is not None else None,
        choix_attendu=ligne.ordre_choix.index(question.bonne_reponse),
    )


async def _erreurs(db: AsyncSession, tentative: TentativeQuiz) -> list[ErreurPartie]:
    """Le récapitulatif de fin de partie : chaque question ratée, la réponse du joueur et la bonne."""
    ratees = [ligne for ligne in await _lignes(db, tentative) if not ligne.correcte]
    if not ratees:
        return []
    questions = {
        q.id: q
        for q in await db.scalars(select(QuestionQuiz).where(QuestionQuiz.id.in_([lg.question_id for lg in ratees])))
    }
    erreurs = []
    for ligne in ratees:
        question = questions[ligne.question_id]
        erreurs.append(
            ErreurPartie(
                rang=ligne.rang,
                enonce=question.enonce,
                ta_reponse=question.choix[ligne.choix] if ligne.choix is not None else None,
                reponse_attendue=question.choix[question.bonne_reponse],
                explication=question.explication,
            )
        )
    return erreurs


async def _finir_reponse(
    db: AsyncSession,
    tentative: TentativeQuiz,
    quiz: Quiz,
    p: ParametresQuiz,
    maintenant: datetime,
    corrigee: ReponseQuiz | None = None,
) -> EtatPartie:
    """Construit l'état renvoyé ; un essai terminé est effacé aussitôt (il ne laisse aucune trace). Pour un quiz des
    jeux, la question à laquelle le joueur vient de répondre est corrigée."""
    resultat = await _etat(db, tentative, quiz, p, maintenant)
    if corrigee is not None and corrigee.correcte is not None and quiz.parcours == PARCOURS_JEUX:
        resultat.correction = await _correction(db, corrigee)
    if tentative.essai and tentative.etat is EtatTentative.terminee:
        await db.execute(delete(TentativeQuiz).where(TentativeQuiz.id == tentative.id))
    return resultat
