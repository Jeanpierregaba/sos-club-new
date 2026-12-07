"""Comptes de démonstration pour la base LOCALE : un par profil, pour tester l'espace admin et les rôles.

    cd backend && uv run python -m app.seed_dev

Chaque lancement crée les comptes `dev.*` manquants, leur donne de nouveaux mots de passe aléatoires et écrit
les accès dans `.comptes-dev.local` à la racine du projet (ignoré par git). Les comptes à droits sensibles ont
une double authentification déjà active : leur secret et leurs codes de secours sont dans le même fichier.
Refusé en production : aucune base réelle ne doit recevoir ces comptes (docs/RULES.md).
"""

import asyncio
import io
import sys
import unicodedata
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid7

from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import LIBELLES_ROLES, RoleDepart
from app.admin.journal import journaliser
from app.admin.models import DoubleAuth
from app.agenda.models import Evenement, NiveauEvenement, Reponse, ReponseEvenement
from app.agenda.schemas import ChampsEvenement
from app.agenda.service import copier as copier_evenement
from app.articles.models import ArticleALaUne
from app.bibliotheque import livres_officiels
from app.bibliotheque.models import CategorieRessource, EtatRessource, Ressource
from app.clubs import activation
from app.clubs.models import CLUB_EN_SERVICE, Adhesion, Club, ClubAxe, EtatAdhesion, EtatClub
from app.clubs.requetes import encadreurs_actifs
from app.comptes.models import Role, Sexe, Utilisateur
from app.config import RACINE_PROJET, settings
from app.db import SessionLocal, engine
from app.eleves import fiche as fiche_eleve
from app.eleves.models import Classe, Eleve, FicheEleve, Reseau
from app.eleves.schemas_fiche import FicheEntree, Responsable
from app.encadreurs.models import Encadreur, EtatVerification, Fonction
from app.fichiers import images
from app.fichiers.stockage import stockage
from app.forums.models import EtatMessage, Forum, ForumMessage, VisibiliteForum
from app.genie_imhotep.editions import aujourdhui
from app.genie_imhotep.models import Bloc, Edition, EncadrantInscrit, EtatInscriptionGenie, Inscription, Participant
from app.jeux import banque_initiale
from app.moderation.models import (
    Contenu,
    DecisionModeration,
    EtatContenu,
    EtatVersion,
    Photo,
    TypeDecision,
    VersionContenu,
    VersionPhoto,
)
from app.moderation.photos import ATTESTATION
from app.points import service as points
from app.points.bareme import ARTICLE_ELEVE
from app.quiz.models import PARCOURS_CERTIFICATION, PLACES, EtatQuiz, QuestionQuiz, Quiz
from app.referentiel.models import Etablissement, Iesg, StatutEtablissement
from app.seed_commun import (
    activer_double_auth,
    mot_de_passe_aleatoire,
    preparer_collaborateur,
    preparer_compte,
    preparer_eleve,
    preparer_encadreur,
    preparer_figurants,
    preparer_semestre,
)
from app.seed_commun import (
    ecrire_fichier as ecrire_acces,
)
from app.visiteurs.models import Region, Visiteur

FICHIER_ACCES = RACINE_PROJET / ".comptes-dev.local"
DOMAINE = "exemple.tg"

# identifiant, prénom, nom, rôle de compte, rôle de collaborateur (None : super-administrateur), DRE
COMPTES: list[tuple[str, str, str, Role, RoleDepart | None | str, str | None]] = [
    ("dev.superadmin", "Sena", "Superadmin", Role.admin, None, None),
    ("dev.national", "Kossi", "National", Role.admin, RoleDepart.admin_national, None),
    ("dev.moderateur", "Afi", "Moderatrice", Role.admin, RoleDepart.moderateur, None),
    ("dev.contenus", "Edem", "Contenus", Role.admin, RoleDepart.gestionnaire_contenus, None),
    ("dev.pedagogie", "Yawa", "Pedagogie", Role.admin, RoleDepart.gestionnaire_pedagogique, None),
    ("dev.clubs.kara", "Komla", "Clubs", Role.admin, RoleDepart.gestionnaire_clubs, "kara"),
    ("dev.agenda", "Ablavi", "Agenda", Role.admin, RoleDepart.gestionnaire_agenda, None),
    ("dev.analyste", "Mawuli", "Analyste", Role.admin, RoleDepart.analyste, None),
    ("dev.encadreur", "Kafui", "Encadrant", Role.encadreur, "", None),
    ("dev.encadreur.attente", "Yao", "Attente", Role.encadreur, "", None),
    ("dev.eleve1", "Ama", "Eleve", Role.eleve, "", None),
    ("dev.eleve2", "Kofi", "Eleve", Role.eleve, "", None),
    ("dev.visiteur", "Edem", "Visiteur", Role.visiteur, "", None),
]

# Profils des élèves (spec 017) : pseudonyme, classe, établissement.
PROFILS_ELEVES = {
    "dev.eleve1": ("Ama du Golfe", Classe.seconde, "Lycée de Tokoin I"),
    "dev.eleve2": ("Kofi Curieux", Classe.troisieme, "Lycée Tokoin Est"),
}
# Profils des encadreurs (spec 018) : fonction, DRE de l'établissement, état. Celui en attente est dans la DRE de
# dev.clubs.kara, pour montrer la file vue d'une DRE.
PROFILS_ENCADREURS = {
    "dev.encadreur": (Fonction.enseignant, "grand-lome", EtatVerification.actif),
    "dev.encadreur.attente": (Fonction.sante, "kara", EtatVerification.en_attente),
}

ENTETE = [
    "# Comptes de développement — base LOCALE uniquement (créés par `python -m app.seed_dev`).",
    "# Ce fichier est ignoré par git. Chaque lancement du seed change les mots de passe.",
    "# Double authentification : ajoute le secret dans ton application (saisie manuelle de la clé),",
    "# ou utilise un code de secours (chacun ne sert qu'une fois).",
    "# Connexion sur /connexion avec l'identifiant ou l'e-mail, puis le mot de passe.",
]


class ProductionRefusee(Exception):
    pass


async def _etablissement_eleve(db: AsyncSession, nom_etablissement: str) -> UUID | None:
    """L'établissement demandé s'il est actif ; sinon le premier actif par ordre alphabétique."""
    actifs = select(Etablissement.id).where(Etablissement.statut == StatutEtablissement.actif)
    return await db.scalar(actifs.where(Etablissement.nom == nom_etablissement)) or await db.scalar(
        actifs.order_by(Etablissement.nom_normalise).limit(1)
    )


async def _etablissement_dre(db: AsyncSession, dre: str) -> UUID | None:
    """Le premier établissement actif de la DRE, par ordre alphabétique."""
    return await db.scalar(
        select(Etablissement.id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .where(Etablissement.statut == StatutEtablissement.actif, Iesg.dre_code == dre)
        .order_by(Etablissement.nom_normalise)
        .limit(1)
    )


async def _preparer_clubs(db: AsyncSession) -> None:
    """Trois clubs de démonstration (spec 033), nés et activés seuls :

    - celui de dev.eleve1 (président) et dev.encadreur, actif : 3 encadrants et 21 élèves confirmés, plus deux élèves
      à confirmer ;
    - celui de dev.eleve2, en constitution ;
    - un club de la DRE Maritime en régularisation (un élève retiré après l'activation).

    Les autres membres sont des figurants « [Test] », sans accès. Relancé : rien en double."""
    eleve1 = await db.get(
        Eleve, (await db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == "dev.eleve1")))
    )
    if eleve1 is None:
        return
    club = await activation.club_de(db, eleve1.etablissement_id)
    if club.president_id is None:
        club.nom = "Club Santé Tokoin"
        club.nom_normalise = "club sante tokoin"
        club.description = "Le club de démonstration, animé par les élèves du lycée."
        club.president_id = eleve1.utilisateur_id
        db.add_all(
            [
                ClubAxe(club_id=club.id, axe_code="sante-environnement"),
                ClubAxe(club_id=club.id, axe_code="sport-secourisme"),
            ]
        )
        await db.flush()
    await preparer_figurants(db, "figurant.tokoin", eleve1.etablissement_id, encadreurs=2, eleves=20)
    for numero in (1, 2):
        compte = await preparer_compte(
            db, f"figurant.tokoin.nouveau{numero}", "[Test]", f"Nouvel élève {numero}", Role.eleve,
            mot_de_passe_aleatoire(), None,
        )  # fmt: skip
        await preparer_eleve(db, compte, f"Nouveau Tokoin {numero}", Classe.sixieme, eleve1.etablissement_id)

    maritime = await _etablissement_dre(db, "maritime")
    if maritime is None:
        return
    await preparer_figurants(db, "figurant.maritime", maritime, encadreurs=3, eleves=21)
    club_maritime = await activation.club_de(db, maritime)
    if club_maritime.etat is EtatClub.actif:
        adhesion = await db.scalar(
            select(Adhesion)
            .where(Adhesion.club_id == club_maritime.id, Adhesion.etat == EtatAdhesion.active)
            .order_by(Adhesion.demande_le.desc())
            .limit(1)
        )
        if adhesion is not None:
            adhesion.etat = EtatAdhesion.retiree
            adhesion.retire_le = datetime.now(UTC)
            adhesion.motif_retrait = "[Test] Départ pour la démonstration de la régularisation."
            await db.flush()
            await activation.recalculer(db, club_maritime.id, "affiliation_retiree")


def _article_de_test(titre: str, axe_code: str) -> dict[str, object]:
    """Un article de démonstration, signalé comme tel : aucun contenu de santé inventé n'est présenté comme réel."""
    return {
        "titre": f"Article de test — {titre}",
        "chapo": "Article de démonstration, rédigé pour essayer la plateforme : son contenu n'est pas validé.",
        "texte": "## Ce que nous avons fait\n\nTexte de **démonstration**.\n\n- une étape\n- une autre étape",
        "axe_code": axe_code,
        "afficher_club": True,
    }


async def _preparer_articles(db: AsyncSession) -> None:
    """Un article publié (élève 1), un en attente (encadreur actif), un à corriger (élève 2), une seule fois."""
    if await db.scalar(select(Contenu.id)):
        return
    ids = {
        identifiant: await db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == identifiant))
        for identifiant in ("dev.eleve1", "dev.eleve2", "dev.encadreur")
    }
    if None in ids.values():
        return
    maintenant = datetime.now(UTC)

    async def article(auteur: str, titre: str, axe: str, etat: EtatContenu) -> tuple[Contenu, VersionContenu]:
        contenu = Contenu(
            id=uuid7(), type="article", auteur_id=ids[auteur], etat=EtatContenu.brouillon, dre_code="grand-lome"
        )
        db.add(contenu)
        await db.flush()
        version = VersionContenu(
            id=uuid7(), contenu_id=contenu.id, numero=1, donnees=_article_de_test(titre, axe),
            etat=EtatVersion.soumise, soumise_le=maintenant,
        )  # fmt: skip
        db.add(version)
        await db.flush()
        contenu.version_travail_id = version.id
        contenu.soumis_le = maintenant
        contenu.etat = etat
        return contenu, version

    publie, version = await article(
        "dev.eleve1", "Un point d'eau dans la cour", "sante-environnement", EtatContenu.brouillon
    )
    club_id = await db.scalar(
        select(Adhesion.club_id).where(Adhesion.eleve_id == ids["dev.eleve1"], Adhesion.etat == EtatAdhesion.active)
    )
    version.etat = EtatVersion.approuvee
    publie.adresse = "article-de-test-un-point-d-eau-dans-la-cour"
    publie.axe_code = "sante-environnement"
    publie.publie_le = maintenant
    publie.club_beneficiaire_id = club_id
    publie.version_publiee_id = version.id
    publie.version_travail_id = None
    publie.etat = EtatContenu.publie
    db.add(DecisionModeration(contenu_id=publie.id, version_id=version.id, decision=TypeDecision.approuver))
    await points.crediter(db, ARTICLE_ELEVE, ids["dev.eleve1"], f"article:{publie.id}")

    await article("dev.encadreur", "Le sport, c'est la santé", "sport-secourisme", EtatContenu.en_attente)
    corriger, version = await article(
        "dev.eleve2", "Bien dormir avant les examens", "genie-imhotep", EtatContenu.a_corriger
    )
    version.etat = EtatVersion.a_corriger
    db.add(
        DecisionModeration(
            contenu_id=corriger.id,
            version_id=version.id,
            decision=TypeDecision.corriger,
            motif="Ajoute la source de tes conseils.",
        )
    )


async def _preparer_photo(db: AsyncSession) -> None:
    """Une photo de démonstration (une image unie générée, aucune personne) sur l'article de test publié, une fois."""
    contenu = await db.scalar(select(Contenu).where(Contenu.adresse == "article-de-test-un-point-d-eau-dans-la-cour"))
    if contenu is None or contenu.version_publiee_id is None:
        return
    if await db.scalar(select(VersionPhoto.photo_id).where(VersionPhoto.version_id == contenu.version_publiee_id)):
        return
    sortie = io.BytesIO()
    Image.new("RGB", (1200, 800), (46, 140, 90)).save(sortie, "JPEG")
    preparees = await images.preparer(sortie.getvalue())
    photo_id = uuid7()
    cles = {taille: f"photos/{photo_id}-{taille}.webp" for taille in ("grande", "vignette")}
    await stockage().enregistrer(cles["grande"], preparees.grande.octets)
    await stockage().enregistrer(cles["vignette"], preparees.vignette.octets)
    db.add(
        Photo(
            id=photo_id, contenu_id=contenu.id, auteur_id=contenu.auteur_id, cle_grande=cles["grande"],
            cle_vignette=cles["vignette"], largeur=preparees.grande.largeur, hauteur=preparees.grande.hauteur,
            octets=len(preparees.grande.octets), attestation=ATTESTATION,
        )
    )  # fmt: skip
    await db.flush()
    db.add(
        VersionPhoto(
            version_id=contenu.version_publiee_id, photo_id=photo_id, ordre=1, legende="Photo de test",
            couverture=True,
        )
    )  # fmt: skip


async def _preparer_commentaires(db: AsyncSession) -> None:
    """Deux commentaires de démonstration sur l'article de test publié (spec 025) : un publié (élève 2), un en attente
    (encadreur actif), une seule fois. Signalés comme tests, sans points."""
    article = await db.scalar(select(Contenu).where(Contenu.adresse == "article-de-test-un-point-d-eau-dans-la-cour"))
    if article is None or await db.scalar(select(Contenu.id).where(Contenu.type == "commentaire")):
        return
    ids = {
        identifiant: await db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == identifiant))
        for identifiant in ("dev.eleve2", "dev.encadreur")
    }
    if None in ids.values():
        return
    maintenant = datetime.now(UTC)
    for auteur, texte, publie in (
        ("dev.eleve2", "[Commentaire de test] Bravo au club, on veut faire pareil chez nous !", True),
        ("dev.encadreur", "[Commentaire de test] Pensez à vérifier la qualité de l'eau chaque mois.", False),
    ):
        contenu = Contenu(
            id=uuid7(), type="commentaire", auteur_id=ids[auteur], etat=EtatContenu.brouillon,
            dre_code="grand-lome", parent_id=article.id,
        )  # fmt: skip
        db.add(contenu)
        await db.flush()
        version = VersionContenu(
            id=uuid7(), contenu_id=contenu.id, numero=1, donnees={"texte": texte},
            etat=EtatVersion.approuvee if publie else EtatVersion.soumise, soumise_le=maintenant,
        )  # fmt: skip
        db.add(version)
        await db.flush()
        contenu.soumis_le = maintenant
        if publie:
            contenu.version_publiee_id = version.id
            contenu.publie_le = maintenant
            contenu.etat = EtatContenu.publie
            db.add(DecisionModeration(contenu_id=contenu.id, version_id=version.id, decision=TypeDecision.approuver))
        else:
            contenu.version_travail_id = version.id
            contenu.etat = EtatContenu.en_attente


async def _preparer_contenus_du_club(db: AsyncSession) -> None:
    """Une actualité publiée et une proposition de fiche en attente pour le club de démonstration (spec 026), une
    fois. Leur auteur est le président du club."""
    club = await db.scalar(select(Club).where(Club.nom == "Club Santé Tokoin", Club.etat == EtatClub.actif))
    if club is None or club.president_id is None:
        return
    if await db.scalar(select(Contenu.id).where(Contenu.club_id == club.id)):
        return
    maintenant = datetime.now(UTC)
    contenus = (
        ("actualite", _article_de_test("Atelier de lavage des mains", "sante-environnement"), True),
        (
            "fiche_club",
            {"description": "[Test] Ateliers d'hygiène chaque jeudi à 16 h.", "axes": ["sante-environnement"]},
            False,
        ),
    )
    for type_contenu, donnees, publie in contenus:
        contenu = Contenu(
            id=uuid7(), type=type_contenu, auteur_id=club.president_id, etat=EtatContenu.brouillon,
            dre_code="grand-lome", club_id=club.id,
        )  # fmt: skip
        db.add(contenu)
        await db.flush()
        version = VersionContenu(
            id=uuid7(), contenu_id=contenu.id, numero=1, donnees=donnees,
            etat=EtatVersion.approuvee if publie else EtatVersion.soumise, soumise_le=maintenant,
        )  # fmt: skip
        db.add(version)
        await db.flush()
        contenu.soumis_le = maintenant
        if publie:
            contenu.adresse = "actualite-de-test-atelier-de-lavage-des-mains"
            contenu.axe_code = "sante-environnement"
            contenu.publie_le = maintenant
            contenu.version_publiee_id = version.id
            contenu.etat = EtatContenu.publie
            db.add(DecisionModeration(contenu_id=contenu.id, version_id=version.id, decision=TypeDecision.approuver))
        else:
            contenu.version_travail_id = version.id
            contenu.etat = EtatContenu.en_attente


async def _preparer_articles_equipe(db: AsyncSession) -> None:
    """Deux articles de l'équipe publiés (spec 061), le premier à la une, et un brouillon, une fois. Leur auteur est
    le compte national de démonstration."""
    if await db.scalar(select(Contenu.id).where(Contenu.type == "article_equipe")):
        return
    auteur_id = await db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == "dev.national"))
    if auteur_id is None:
        return
    maintenant = datetime.now(UTC)
    articles = (
        ("Lancement de la saison des Clubs Santé", "sante-environnement", True),
        ("Les finales nationales approchent", "genie-imhotep", True),
        ("Bilan des campagnes d'hygiène", "sante-environnement", False),
    )
    une_id = None
    for rang, (titre, axe, publie) in enumerate(articles):
        contenu = Contenu(id=uuid7(), type="article_equipe", auteur_id=auteur_id, etat=EtatContenu.brouillon)
        db.add(contenu)
        await db.flush()
        version = VersionContenu(
            id=uuid7(), contenu_id=contenu.id, numero=1, donnees=_article_de_test(titre, axe),
            etat=EtatVersion.approuvee if publie else EtatVersion.travail,
            soumise_le=maintenant if publie else None,
        )  # fmt: skip
        db.add(version)
        await db.flush()
        if publie:
            contenu.adresse = f"article-de-test-equipe-{rang + 1}"
            contenu.axe_code = axe
            contenu.publie_le = maintenant - timedelta(days=rang)
            contenu.soumis_le = maintenant
            contenu.version_publiee_id = version.id
            contenu.etat = EtatContenu.publie
            db.add(
                DecisionModeration(
                    contenu_id=contenu.id, version_id=version.id, decision=TypeDecision.approuver, decide_par=auteur_id
                )
            )
            une_id = une_id or contenu.id
        else:
            contenu.version_travail_id = version.id
    await db.flush()
    db.add(ArticleALaUne(contenu_id=une_id, choisi_par_id=auteur_id))


async def _preparer_agenda(db: AsyncSession) -> None:
    """Spec 041 : deux événements publiés et un en attente pour le club de démonstration, un événement national, et la
    réponse de dev.eleve1. Une fois : rien n'est ajouté si l'agenda contient déjà un événement."""
    club = await db.scalar(select(Club).where(Club.nom == "Club Santé Tokoin", Club.etat == EtatClub.actif))
    if club is None or club.president_id is None or await db.scalar(select(Evenement.id).limit(1)):
        return
    maintenant = datetime.now(UTC)

    def champs(titre: str, type_evenement: str, jours: int, heure: int) -> dict[str, object]:
        jour = (maintenant + timedelta(days=jours)).date()
        debut = datetime(jour.year, jour.month, jour.day, heure, 0)
        return {
            "titre": f"[Test] {titre}", "type": type_evenement, "axe_code": "sante-environnement",
            "objectif": "Contenu de démonstration.", "description": "Événement de démonstration de l'agenda (spec 041).",
            "lieu": "Cour du lycée", "en_ligne": False, "lien": None, "public_vise": "Membres du club",
            "debut": debut.isoformat(timespec="minutes"), "fin": (debut + timedelta(hours=2)).isoformat(timespec="minutes"),
            "places": 30,
        }  # fmt: skip

    evenements = (
        (champs("Causerie sur le paludisme", "sensibilisation", 5, 15), True),
        (champs("Opération salubrité de la cour", "assainissement", 12, 8), True),
        (champs("Formation aux premiers secours", "formation", 20, 14), False),
    )
    for donnees, publie in evenements:
        contenu = Contenu(
            id=uuid7(), type="evenement", auteur_id=club.president_id, etat=EtatContenu.brouillon,
            dre_code="grand-lome", club_id=club.id, soumis_le=maintenant,
        )  # fmt: skip
        db.add(contenu)
        await db.flush()
        version = VersionContenu(
            id=uuid7(), contenu_id=contenu.id, numero=1, donnees=donnees,
            etat=EtatVersion.approuvee if publie else EtatVersion.soumise, soumise_le=maintenant,
        )  # fmt: skip
        db.add(version)
        await db.flush()
        if not publie:
            contenu.version_travail_id = version.id
            contenu.etat = EtatContenu.en_attente
            continue
        contenu.publie_le = maintenant
        contenu.version_publiee_id = version.id
        contenu.etat = EtatContenu.publie
        contenu.axe_code = "sante-environnement"
        db.add(DecisionModeration(contenu_id=contenu.id, version_id=version.id, decision=TypeDecision.approuver))
        evenement = Evenement(
            id=contenu.id, contenu_id=contenu.id, niveau=NiveauEvenement.club, club_id=club.id,
            dre_code="grand-lome", publie=True, cree_par=club.president_id,
        )  # fmt: skip
        copier_evenement(evenement, ChampsEvenement.model_validate(donnees))
        db.add(evenement)
        await db.flush()
        eleve = await db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == "dev.eleve1"))
        if eleve is not None:
            db.add(ReponseEvenement(evenement_id=evenement.id, eleve_id=eleve, reponse=Reponse.participe,
                                    repondu_le=maintenant))  # fmt: skip
    national = Evenement(niveau=NiveauEvenement.national, publie=True)
    copier_evenement(
        national,
        ChampsEvenement.model_validate(
            champs("Finale nationale Génie Imhotep", "concours", 30, 9) | {"axe_code": "genie-imhotep", "places": None}
        ),
    )
    db.add(national)


async def _preparer_forums(db: AsyncSession) -> None:
    """Spec 058 : un forum privé du club de démonstration avec deux messages, et un forum public en attente de l'équipe.
    Une fois : rien n'est ajouté s'il existe déjà un forum."""
    club = await db.scalar(select(Club).where(Club.nom == "Club Santé Tokoin", Club.etat == EtatClub.actif))
    comptes = ("dev.encadreur", "dev.eleve1")
    ids = {
        identifiant: id_
        for identifiant, id_ in await db.execute(
            select(Utilisateur.identifiant, Utilisateur.id).where(Utilisateur.identifiant.in_(comptes))
        )
    }
    if club is None or len(ids) < len(comptes) or await db.scalar(select(Forum.id).limit(1)):
        return
    maintenant = datetime.now(UTC)
    prive = Forum(
        id=uuid7(), club_id=club.id, cree_par=ids["dev.encadreur"], visibilite=VisibiliteForum.prive,
        titre="[Test] Notre journée sans plastique", axe_code="sante-environnement",
        presentation="Contenu de démonstration : on prépare ici la journée du mois prochain.",
        dernier_message_le=maintenant,
    )  # fmt: skip
    db.add(prive)
    await db.flush()
    for auteur, texte in (
        ("dev.encadreur", "Contenu de démonstration : quelles sont tes idées ?"),
        ("dev.eleve1", "Contenu de démonstration : je peux m'occuper des affiches."),
    ):
        db.add(
            ForumMessage(
                id=uuid7(), forum_id=prive.id, auteur_id=ids[auteur], texte=texte, etat=EtatMessage.visible,
                cree_le=maintenant,
            )
        )  # fmt: skip
    contenu = Contenu(
        id=uuid7(), type="forum", auteur_id=ids["dev.encadreur"], etat=EtatContenu.en_attente, dre_code="grand-lome",
        club_id=club.id, soumis_le=maintenant,
    )  # fmt: skip
    db.add(contenu)
    await db.flush()
    version = VersionContenu(
        id=uuid7(), contenu_id=contenu.id, numero=1, etat=EtatVersion.soumise, soumise_le=maintenant,
        donnees={
            "titre": "[Test] Bien dormir avant les examens", "axe_code": "sante-environnement",
            "presentation": "Contenu de démonstration : comment t'organises-tu pour garder des nuits complètes ?",
        },
    )  # fmt: skip
    db.add(version)
    await db.flush()
    contenu.version_travail_id = version.id
    db.add(
        Forum(
            id=uuid7(), club_id=club.id, cree_par=ids["dev.encadreur"], visibilite=VisibiliteForum.public,
            contenu_id=contenu.id,
        )
    )  # fmt: skip


async def _preparer_quiz(db: AsyncSession) -> None:
    """Trois quiz de démonstration (spec 027), une fois : un publié (18 questions), un soumis par le gestionnaire
    pédagogique (à publier par un autre compte), un brouillon. Marqués « Contenu de test » : des calculs, aucun
    contenu de santé inventé (docs/RULES.md)."""
    if await db.scalar(select(Quiz.id)):
        return
    pedagogie = await db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == "dev.pedagogie"))
    if pedagogie is None:
        return
    maintenant = datetime.now(UTC)
    quiz_de_test = (
        ("[Test] Quiz de démonstration — calcul", EtatQuiz.publie, 18),
        ("[Test] Quiz à publier", EtatQuiz.soumis, 15),
        ("[Test] Quiz en préparation", EtatQuiz.brouillon, 5),
    )
    for titre, etat, nombre in quiz_de_test:
        publie = etat is EtatQuiz.publie
        quiz = Quiz(
            id=uuid7(), titre=titre, description="Quiz de démonstration pour essayer la plateforme, non validé.",
            axe_code="sante-environnement", etat=etat, contenu_de_test=True, contributeurs=[pedagogie],
            soumis_par=pedagogie if etat is not EtatQuiz.brouillon else None,
            soumis_le=maintenant if etat is not EtatQuiz.brouillon else None,
            validateur_nom="Compte de test" if publie else None,
            validateur_qualite="Contenu de démonstration" if publie else None,
            publie_le=maintenant if publie else None,
        )  # fmt: skip
        db.add(quiz)
        await db.flush()
        for i in range(1, nombre + 1):
            somme = i + 2
            question = QuestionQuiz(
                quiz_id=quiz.id, enonce=f"Question de test {i} : combien font {i} + 2 ?",
                choix=[str(somme), str(somme + 1), str(somme - 1)], bonne_reponse=0, ordre=i,
            )  # fmt: skip
            db.add(question)


def _pdf_de_test(titre: str) -> bytes:
    """Un PDF d'une page qui ne dit qu'une chose : c'est un document de test (texte ASCII, police standard)."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    police = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(police)})}
    )
    texte = unicodedata.normalize("NFKD", titre).encode("ascii", "ignore").decode().replace("(", "").replace(")", "")
    contenu = DecodedStreamObject()
    contenu.set_data(
        f"BT /F1 22 Tf 60 760 Td ({texte}) Tj 0 -40 Td /F1 14 Tf "
        "(Document de demonstration - contenu de test, non valide.) Tj ET".encode()
    )
    page[NameObject("/Contents")] = writer._add_object(contenu)
    sortie = io.BytesIO()
    writer.write(sortie)
    return sortie.getvalue()


async def _preparer_bibliotheque(db: AsyncSession) -> None:
    """Quatre ressources de démonstration (spec 028), une fois : deux magazines et un guide publiés, une fiche soumise
    par le gestionnaire pédagogique (à publier par un autre compte). Marquées « Contenu de test » : des PDF d'une
    page qui le disent, aucun contenu de santé inventé (docs/RULES.md)."""
    if await db.scalar(select(Ressource.id)):
        return
    pedagogie = await db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == "dev.pedagogie"))
    if pedagogie is None:
        return
    maintenant = datetime.now(UTC)
    disque = stockage()
    ressources = (
        ("[Test] Magazine de démonstration n° 2", CategorieRessource.magazine, EtatRessource.publie, (46, 140, 90)),
        ("[Test] Magazine de démonstration n° 1", CategorieRessource.magazine, EtatRessource.publie, (40, 90, 170)),
        ("[Test] Guide d'action de démonstration", CategorieRessource.guide, EtatRessource.publie, None),
        ("[Test] Fiche pratique à publier", CategorieRessource.fiche, EtatRessource.soumis, None),
    )
    for rang, (titre, categorie, etat, couleur) in enumerate(ressources):
        identifiant = uuid7()
        octets = _pdf_de_test(titre)
        cle = f"ressources/{identifiant}-document.pdf"
        await disque.enregistrer(cle, octets)
        grande = vignette = None
        if couleur is not None:
            sortie = io.BytesIO()
            Image.new("RGB", (900, 1200), couleur).save(sortie, "JPEG")
            preparees = await images.preparer(sortie.getvalue())
            grande, vignette = f"ressources/{identifiant}-grande.webp", f"ressources/{identifiant}-vignette.webp"
            await disque.enregistrer(grande, preparees.grande.octets)
            await disque.enregistrer(vignette, preparees.vignette.octets)
        publiee = etat is EtatRessource.publie
        db.add(
            Ressource(
                id=identifiant, titre=titre, description="Ressource de démonstration pour essayer la plateforme.",
                categorie=categorie, axe_code="sante-environnement" if categorie is CategorieRessource.guide else None,
                parution=f"N° {2 - rang}" if categorie is CategorieRessource.magazine else None, etat=etat,
                contenu_de_test=True, contributeurs=[pedagogie], fichier_cle=cle, fichier_octets=len(octets), pages=1,
                couverture_grande=grande, couverture_vignette=vignette, soumis_par=pedagogie, soumis_le=maintenant,
                validateur_nom="Compte de test" if publiee else None,
                validateur_qualite="Contenu de démonstration" if publiee else None,
                # Le premier magazine est le plus récent.
                publie_le=maintenant.replace(microsecond=0) - timedelta(days=rang) if publiee else None,
                deja_publiee=publiee,
            )
        )  # fmt: skip


async def _preparer_certification(db: AsyncSession) -> None:
    """Le parcours Génie Imhotep de démonstration (spec 029, 034) : un fascicule publié et un quiz publié par place
    (20), reliés à ce fascicule ; une base qui en a déjà reçoit les places manquantes. Marqués « Contenu de test » :
    des calculs et un PDF qui le dit, aucun contenu de santé inventé (docs/RULES.md)."""
    occupees = set(
        await db.scalars(
            select(Quiz.place).where(Quiz.parcours == PARCOURS_CERTIFICATION, Quiz.etat == EtatQuiz.publie)
        )
    )
    manquantes = [place for place in range(1, PLACES + 1) if place not in occupees]
    if not manquantes:
        return
    pedagogie = await db.scalar(select(Utilisateur.id).where(Utilisateur.identifiant == "dev.pedagogie"))
    if pedagogie is None:
        return
    maintenant = datetime.now(UTC)
    titre = "[Test] Fascicule de démonstration du parcours Génie Imhotep"
    existant = await db.scalar(select(Ressource.id).where(Ressource.titre == titre))
    if existant is not None:
        await _quiz_de_certification(db, manquantes, existant, pedagogie, maintenant)
        return
    identifiant = uuid7()
    octets = _pdf_de_test(titre)
    cle = f"ressources/{identifiant}-document.pdf"
    await stockage().enregistrer(cle, octets)
    db.add(
        Ressource(
            id=identifiant, titre=titre, description="Fascicule de démonstration pour essayer le parcours.",
            categorie=CategorieRessource.fascicule, etat=EtatRessource.publie, contenu_de_test=True,
            contributeurs=[pedagogie], fichier_cle=cle, fichier_octets=len(octets), pages=1, soumis_par=pedagogie,
            soumis_le=maintenant, validateur_nom="Compte de test", validateur_qualite="Contenu de démonstration",
            publie_le=maintenant.replace(microsecond=0), deja_publiee=True,
        )
    )  # fmt: skip
    await db.flush()
    await _quiz_de_certification(db, manquantes, identifiant, pedagogie, maintenant)


async def _quiz_de_certification(
    db: AsyncSession, places: list[int], fascicule: UUID, pedagogie: UUID, maintenant: datetime
) -> None:
    for place in places:
        quiz = Quiz(
            id=uuid7(), titre=f"[Test] Génie Imhotep — quiz {place}",
            description="Quiz de démonstration du parcours de certification, non validé.",
            axe_code="sante-environnement", etat=EtatQuiz.publie, contenu_de_test=True, contributeurs=[pedagogie],
            parcours=PARCOURS_CERTIFICATION, place=place, ressource_id=fascicule, soumis_par=pedagogie,
            soumis_le=maintenant, validateur_nom="Compte de test", validateur_qualite="Contenu de démonstration",
            publie_le=maintenant,
        )  # fmt: skip
        db.add(quiz)
        await db.flush()
        for i in range(1, 16):
            somme = i + place
            db.add(
                QuestionQuiz(
                    quiz_id=quiz.id, enonce=f"Question de test {i} : combien font {i} + {place} ?",
                    choix=[str(somme), str(somme + 1), str(somme - 1)], bonne_reponse=0, ordre=i,
                )
            )  # fmt: skip


async def _preparer_fiche(db: AsyncSession, utilisateur: Utilisateur) -> None:
    """Fiche d'adhésion de démonstration (spec 030) : valeurs fictives, signalées comme contenu de test."""
    if await db.get(FicheEleve, utilisateur.id) is not None:
        return
    entree = FicheEntree(
        numero_adhesion="TEST-001",
        prefecture="Golfe",
        commune="Golfe 1",
        canton="Contenu de test",
        sexe=Sexe.feminin,
        date_naissance=date(datetime.now(UTC).year - 16, 3, 14),
        lieu_naissance="Lomé (Contenu de test)",
        responsable=Responsable(nom="Parent de test", telephone="+22800000002"),
        axes=["genie-imhotep", "sante-environnement"],
        reseaux=[Reseau.facebook],
        engagement=True,
    )
    await fiche_eleve.enregistrer_a_linscription(db, utilisateur.id, entree)


async def _preparer_visiteur(db: AsyncSession, utilisateur: Utilisateur) -> None:
    """Visiteur à l'adresse confirmée (spec 030) : il se connecte sans code."""
    utilisateur.telephone = "+22800000003"
    utilisateur.email_confirme_le = utilisateur.email_confirme_le or datetime.now(UTC)
    utilisateur.consentement_le = utilisateur.consentement_le or datetime.now(UTC)
    if await db.get(Visiteur, utilisateur.id) is None:
        db.add(
            Visiteur(utilisateur_id=utilisateur.id, ville="Lomé", region=Region.maritime,
                     statut="Contenu de test", charte_version=settings.version_charte)
        )  # fmt: skip
    await db.flush()


async def _preparer_genie(db: AsyncSession) -> None:
    """Spec 068 : la dernière édition du championnat ouverte aux inscriptions, et la fiche envoyée du club de la DRE
    Maritime, à valider par l'équipe ; le club de dev.encadreur reste à inscrire. Une fois : rien n'est ajouté s'il
    existe déjà une inscription."""
    edition = await db.scalar(select(Edition).order_by(Edition.numero.desc()).limit(1))
    if edition is None or await db.scalar(select(Inscription.id).limit(1)):
        return
    if edition.inscriptions_du is None and edition.close_le is None:
        edition.inscriptions_du = aujourdhui() - timedelta(days=7)
        edition.inscriptions_au = aujourdhui() + timedelta(days=45)
    maritime = await _etablissement_dre(db, "maritime")
    club = await activation.club_de(db, maritime) if maritime else None
    if club is None or club.etat not in CLUB_EN_SERVICE:
        return
    membres = list(
        await db.scalars(
            select(Adhesion.eleve_id)
            .where(Adhesion.club_id == club.id, Adhesion.etat == EtatAdhesion.active)
            .order_by(Adhesion.demande_le)
            .limit(8)
        )
    )
    encadrants = list(await db.scalars(encadreurs_actifs(club.id).limit(2)))
    if len(membres) < 6 or not encadrants:
        return
    maintenant = datetime.now(UTC)
    inscription = Inscription(
        id=uuid7(), edition_id=edition.id, club_id=club.id, etat=EtatInscriptionGenie.envoyee,
        commune="[Test] Tsévié", chef_nom="[Test] Directeur", chef_prenom="Démonstration",
        chef_telephone="+228 90 00 00 00", attestee_le=maintenant, envoyee_le=maintenant,
        envoyee_par=encadrants[0], cree_par=encadrants[0],
    )  # fmt: skip
    db.add(inscription)
    await db.flush()
    for rang, eleve_id in enumerate(membres, start=1):
        bloc, place = (Bloc.titulaire, rang) if rang <= 6 else (Bloc.remplacant, rang - 6)
        db.add(
            Participant(
                id=uuid7(), inscription_id=inscription.id, edition_id=edition.id, eleve_id=eleve_id, bloc=bloc,
                rang=place,
            )
        )  # fmt: skip
    for rang, encadreur_id in enumerate(encadrants, start=1):
        db.add(EncadrantInscrit(inscription_id=inscription.id, encadreur_id=encadreur_id, rang=rang))
    await db.flush()


async def semer(db: AsyncSession) -> list[dict[str, str]]:
    """Prépare tous les comptes `dev.*` et renvoie leurs accès. Valide la transaction."""
    if settings.production:
        raise ProductionRefusee
    acces: list[dict[str, str]] = []
    await preparer_semestre(db)
    await banque_initiale.charger(db)
    for identifiant, prenom, nom, role, role_depart, dre in COMPTES:
        mot_de_passe = mot_de_passe_aleatoire()
        email = None if role is Role.eleve else f"{identifiant}@{DOMAINE}"
        utilisateur = await preparer_compte(db, identifiant, prenom, nom, role, mot_de_passe, email)
        ligne = {"identifiant": identifiant, "mot_de_passe": mot_de_passe}
        if utilisateur.email:
            ligne["email"] = utilisateur.email
        if role is Role.admin:
            depart = role_depart if isinstance(role_depart, RoleDepart) else None
            sensible = await preparer_collaborateur(db, utilisateur, depart, dre)
            ligne["profil"] = LIBELLES_ROLES[depart] if depart else "Super-administrateur"
            ligne["perimetre"] = f"DRE {dre}" if dre else "National"
            if sensible:
                secret, codes = await activer_double_auth(db, utilisateur)
                ligne["secret_totp"] = secret
                ligne["codes_secours"] = ", ".join(codes)
            else:
                await db.execute(delete(DoubleAuth).where(DoubleAuth.utilisateur_id == utilisateur.id))
        elif role is Role.visiteur:
            await _preparer_visiteur(db, utilisateur)
            ligne["profil"] = "Visiteur (adresse confirmée)"
        else:
            ligne["profil"] = "Encadrant" if role is Role.encadreur else "Élève"
            if role is Role.eleve:
                affiche, classe, nom_etablissement = PROFILS_ELEVES[identifiant]
                etablissement_id = await _etablissement_eleve(db, nom_etablissement)
                if etablissement_id is not None:
                    # Spec 033 : dev.eleve1 est membre confirmé du club actif ; dev.eleve2 attend la confirmation.
                    await preparer_eleve(
                        db, utilisateur, affiche, classe, etablissement_id, confirmer=identifiant == "dev.eleve1"
                    )
                    # dev.eleve2 reste sans fiche : son espace montre l'invitation à la compléter.
                    if identifiant == "dev.eleve1":
                        await _preparer_fiche(db, utilisateur)
            else:
                fonction, dre_etablissement, etat = PROFILS_ENCADREURS[identifiant]
                # Spec 033 : dev.encadreur encadre le club de dev.eleve1, qu'il suit dans « Mon Club Santé ».
                etablissement_id = (
                    await _etablissement_eleve(db, PROFILS_ELEVES["dev.eleve1"][2])
                    if identifiant == "dev.encadreur"
                    else await _etablissement_dre(db, dre_etablissement)
                )
                if etablissement_id is not None:
                    await preparer_encadreur(db, utilisateur, fonction, etablissement_id, etat)
                # Spec 030 : téléphone (fictif) et discipline ; « dev.encadreur.attente » reste sans téléphone.
                if identifiant == "dev.encadreur":
                    utilisateur.telephone = "+22800000001"
                    encadreur = await db.get(Encadreur, utilisateur.id)
                    if encadreur is not None:
                        encadreur.discipline = "SVT (Contenu de test)"
                ligne["profil"] += " (actif)" if etat is EtatVerification.actif else " (en attente)"
        acces.append(ligne)
    await _preparer_clubs(db)
    await _preparer_articles(db)
    await _preparer_photo(db)
    await _preparer_commentaires(db)
    await _preparer_contenus_du_club(db)
    await _preparer_articles_equipe(db)
    await _preparer_agenda(db)
    await _preparer_forums(db)
    await _preparer_quiz(db)
    await _preparer_bibliotheque(db)
    await _preparer_certification(db)
    await _preparer_genie(db)
    journaliser(db, "comptes_de_developpement_prepares", details={"comptes": [c[0] for c in COMPTES]})
    await db.commit()
    return acces


def ecrire_fichier(acces: list[dict[str, str]], chemin: Path = FICHIER_ACCES) -> None:
    ecrire_acces(acces, chemin, ENTETE)


async def _principal() -> list[dict[str, str]]:
    try:
        async with SessionLocal() as db:
            acces = await semer(db)
            # Les livres officiels de la bibliothèque (spec 050), comme au déploiement.
            await livres_officiels.charger(db)
            return acces
    finally:
        await engine.dispose()


def main() -> int:
    try:
        acces = asyncio.run(_principal())
    except ProductionRefusee:
        print("Refusé : ces comptes de démonstration ne vont jamais sur une base de production.", file=sys.stderr)
        return 1
    ecrire_fichier(acces)
    # Les mots de passe ne s'affichent pas : ils restent dans le fichier, hors de l'historique du terminal.
    print(f"{len(acces)} comptes prêts. Accès dans {FICHIER_ACCES.name} (racine du projet, ignoré par git).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
