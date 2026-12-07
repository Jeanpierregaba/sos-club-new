"""Aides communes aux tests du Championnat Génie Imhotep (spec 068) : une édition ouverte, un club actif avec ses
membres et ses encadrants, et des collaborateurs de l'équipe."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.comptes.models import Utilisateur
from app.genie_imhotep.models import Bloc, EncadrantInscrit, EtatInscriptionGenie, Inscription, Participant
from app.referentiel.models import Etablissement, Iesg
from tests.conftest import Navigateur, connecter_admin, etablissement_de
from tests.espace_club import adherer, connecter, rattacher

ADMIN = "/api/admin/genie-imhotep"
CLUB = "/api/mon-club/genie-imhotep"
PUBLIC = "/api/genie-imhotep"

TOUT = {
    ("tableau_de_bord", "consulter"),
    ("genie_imhotep", "consulter"),
    ("genie_imhotep", "creer"),
    ("genie_imhotep", "modifier"),
    ("genie_imhotep", "approuver"),
    ("genie_imhotep", "exporter"),
}


def aujourdhui() -> date:
    return datetime.now(UTC).date()


def entree_edition(numero: int = 2, **autres: Any) -> dict[str, Any]:
    jour = aujourdhui()
    return {
        "numero": numero,
        "annee_scolaire": f"{2024 + numero}-{2025 + numero}",
        "inscriptions_du": (jour - timedelta(days=1)).isoformat(),
        "inscriptions_au": (jour + timedelta(days=30)).isoformat(),
        "coup_envoi": (datetime.now(UTC) + timedelta(days=60)).isoformat(),
        **autres,
    }


def edition_en_jeu(admin: Any, **autres: Any) -> dict[str, Any]:
    """Une édition aux inscriptions closes et au coup d'envoi passé : les résultats se saisissent."""
    jour = aujourdhui()
    return ouvrir_edition(
        admin,
        inscriptions_du=(jour - timedelta(days=40)).isoformat(),
        inscriptions_au=(jour - timedelta(days=1)).isoformat(),
        coup_envoi=(datetime.now(UTC) - timedelta(hours=1)).isoformat(),
        **autres,
    )


def collaborateur(client: Any, creer_collaborateur: Callable[..., Any], identifiant: str, **options: Any) -> Navigateur:
    creer_collaborateur(identifiant, double_auth=True, **options)
    navigateur = Navigateur(client)
    reponse = connecter_admin(navigateur, identifiant)  # type: ignore[arg-type]
    assert reponse.status_code == 200, reponse.text
    return navigateur


def ouvrir_edition(admin: Any, **autres: Any) -> dict[str, Any]:
    reponse = admin.post(f"{ADMIN}/editions", json=entree_edition(**autres))
    assert reponse.status_code == 200, reponse.text
    return dict(reponse.json())


@dataclass
class ClubTest:
    club: Any
    eleves: list[Utilisateur]
    encadreurs: list[Utilisateur]
    encadrant: Navigateur
    etablissement_id: Any


def monter_club(
    client: Any,
    en_base: Callable[..., Any],
    creer_eleve: Callable[..., Utilisateur],
    creer_encadreur: Callable[..., Utilisateur],
    creer_club: Callable[..., Any],
    *,
    prefixe: str = "",
    dre: str = "grand-lome",
    nombre_eleves: int = 8,
    etablissement_id: Any = None,
) -> ClubTest:
    """Un club actif : `nombre_eleves` membres (le premier préside) et deux encadrants rattachés avec un téléphone."""
    lieu = etablissement_id or etablissement_de(en_base, dre)
    eleves = [
        creer_eleve(f"{prefixe}eleve{i}", f"{prefixe}Joueur {i}", dre=dre, etablissement_id=lieu)
        for i in range(1, nombre_eleves + 1)
    ]
    club = creer_club(eleves[0], nom=f"Club Santé {prefixe or 'Test'}")
    for eleve in eleves[1:]:
        adherer(en_base, eleve, club)
    encadreurs = [creer_encadreur(f"{prefixe}enc{i}", dre=dre, etablissement_id=lieu) for i in (1, 2)]
    for numero, encadreur in enumerate(encadreurs, start=1):
        rattacher(en_base, encadreur, club)

        async def telephone(db: AsyncSession, cible: Any = encadreur.id, n: int = numero) -> None:
            await db.execute(update(Utilisateur).where(Utilisateur.id == cible).values(telephone=f"+22890000{n:03}"))

        en_base(telephone)
    return ClubTest(club, eleves, encadreurs, connecter(client, f"{prefixe}enc1"), lieu)


def fiche(club: ClubTest, *, version: int | None = None, titulaires: int = 6, remplacants: int = 2) -> dict[str, Any]:
    eleves = club.eleves
    return {
        "version": version,
        "commune": "Golfe 1",
        "chef_nom": "Amegee",
        "chef_prenom": "Komi",
        "chef_telephone": "+22891000000",
        "chef_email": "proviseur@lycee.tg",
        "titulaires": [{"eleve_id": str(e.id), "contact": None} for e in eleves[:titulaires]],
        "remplacants": [
            {"eleve_id": str(e.id), "contact": None} for e in eleves[titulaires : titulaires + remplacants]
        ],
        "encadrants": [str(club.encadreurs[0].id)],
    }


def reussi(reponse: Any) -> dict[str, Any]:
    assert reponse.status_code == 200, reponse.text
    return dict(reponse.json())


def inscrire(club: ClubTest, **options: Any) -> dict[str, Any]:
    """Enregistre puis envoie une fiche complète ; renvoie la fiche du club."""
    enregistree = reussi(club.encadrant.put(CLUB, json=fiche(club, **options)))
    version = enregistree["inscription"]["version"]
    return reussi(club.encadrant.post(f"{CLUB}/envoyer", json={"version": version, "attestation": True}))


def etablissements(en_base: Callable[..., Any], dre: str, nombre: int) -> list[Any]:
    """Des établissements distincts d'une DRE, un par club."""
    return list(
        en_base(
            lambda db: db.scalars(
                select(Etablissement.id)
                .join(Iesg, Iesg.id == Etablissement.iesg_id)
                .where(Iesg.dre_code == dre)
                .order_by(Etablissement.nom)
                .limit(nombre)
            )
        )
    )


def valider_en_base(
    en_base: Callable[..., Any],
    club: ClubTest,
    edition_id: str,
    etat: EtatInscriptionGenie = EtatInscriptionGenie.validee,
) -> UUID:
    """Une inscription déjà validée (6 titulaires, un encadrant), sans passer par la fiche : pour les résultats."""

    async def inserer(db: AsyncSession) -> UUID:
        maintenant = datetime.now(UTC)
        inscription = Inscription(
            id=uuid7(), edition_id=UUID(edition_id), club_id=club.club.id, etat=etat, envoyee_le=maintenant,
            decide_le=maintenant, commune="Golfe 1", chef_nom="Amegee", chef_prenom="Komi",
            chef_telephone="+22891000000", attestee_le=maintenant,
        )  # fmt: skip
        db.add(inscription)
        await db.flush()
        for rang, eleve in enumerate(club.eleves[:6], start=1):
            db.add(
                Participant(
                    id=uuid7(), inscription_id=inscription.id, edition_id=inscription.edition_id, eleve_id=eleve.id,
                    bloc=Bloc.titulaire, rang=rang, contact="+22890111111",
                )
            )  # fmt: skip
        db.add(EncadrantInscrit(inscription_id=inscription.id, encadreur_id=club.encadreurs[0].id, rang=1))
        return inscription.id

    return UUID(str(en_base(inserer)))
