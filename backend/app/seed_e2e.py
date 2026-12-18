"""Base et comptes jetables de la suite Playwright (spec 066). Lancé par la suite elle-même, jamais à la main :

    uv run python -m app.seed_e2e preparer   # crée la base sosclub_e2e si besoin et la migre
    uv run python -m app.seed_e2e comptes    # (re)crée les comptes de test

Les mots de passe et le secret de double authentification viennent des variables E2E_MOT_DE_PASSE et
E2E_SECRET_TOTP, générés par la suite à chaque exécution : rien n'est écrit dans le dépôt ni affiché. Le script
refuse toute autre base que `sosclub_e2e` sur la machine locale : il efface les essais de connexion et les sessions.
"""

import asyncio
import os
import subprocess
import sys
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, make_url, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.admin.models import DoubleAuth
from app.comptes.models import Role, Session, StatutCompte, TentativeConnexion, Utilisateur
from app.config import RACINE_PROJET, settings
from app.eleves.models import Classe
from app.encadreurs.models import EtatVerification, Fonction
from app.referentiel.models import Etablissement, StatutEtablissement
from app.seed_commun import (
    preparer_collaborateur,
    preparer_compte,
    preparer_eleve,
    preparer_encadreur,
    preparer_semestre,
)
from app.visiteurs.models import Region, Visiteur

BASE_E2E = "sosclub_e2e"
HOTES_LOCAUX = {"127.0.0.1", "localhost", "::1"}
DOMAINE = "exemple.tg"


class BaseRefusee(Exception):
    pass


def verifier_la_base() -> None:
    """Seule la base dédiée, sur la machine locale (ou le service de la CI), reçoit ces comptes."""
    url = make_url(settings.database_url)
    if settings.production or url.database != BASE_E2E or url.host not in HOTES_LOCAUX:
        raise BaseRefusee


async def _creer_la_base() -> None:
    serveur = make_url(settings.database_url).set(database="postgres")
    moteur = create_async_engine(serveur, isolation_level="AUTOCOMMIT")
    try:
        async with moteur.connect() as connexion:
            existe = await connexion.scalar(text("SELECT 1 FROM pg_database WHERE datname = :nom"), {"nom": BASE_E2E})
            if not existe:
                await connexion.execute(text(f'CREATE DATABASE "{BASE_E2E}"'))
    finally:
        await moteur.dispose()


def preparer() -> None:
    asyncio.run(_creer_la_base())
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=RACINE_PROJET / "backend", check=True)


async def _etablissement(db: AsyncSession) -> UUID:
    etablissement = await db.scalar(
        select(Etablissement.id)
        .where(Etablissement.statut == StatutEtablissement.actif)
        .order_by(Etablissement.nom_normalise)
        .limit(1)
    )
    assert etablissement is not None, "L'annuaire des établissements est vide : migrations incomplètes ?"
    return etablissement


async def _compte(db: AsyncSession, identifiant: str, prenom: str, role: Role, mot_de_passe: str) -> Utilisateur:
    email = None if role is Role.eleve else f"{identifiant}@{DOMAINE}"
    return await preparer_compte(db, identifiant, prenom, "Test", role, mot_de_passe, email)


async def _double_auth(db: AsyncSession, utilisateur: Utilisateur, secret: str) -> None:
    await db.execute(delete(DoubleAuth).where(DoubleAuth.utilisateur_id == utilisateur.id))
    db.add(
        DoubleAuth(
            utilisateur_id=utilisateur.id,
            secret_chiffre=settings.fernet().encrypt(secret.encode()).decode(),
            active_le=datetime.now(UTC),
        )
    )


async def semer(db: AsyncSession, mot_de_passe: str, secret: str) -> None:
    verifier_la_base()
    # Chaque exécution repart propre : pas de blocage hérité d'un essai précédent, aucune session ouverte.
    await db.execute(delete(TentativeConnexion))
    await db.execute(delete(Session))
    await preparer_semestre(db)
    etablissement = await _etablissement(db)

    eleve = await _compte(db, "e2e.eleve", "Ama", Role.eleve, mot_de_passe)
    await preparer_eleve(db, eleve, "Testeur Agile", Classe.seconde, etablissement, confirmer=True)

    suspendu = await _compte(db, "e2e.suspendu", "Kofi", Role.eleve, mot_de_passe)
    await preparer_eleve(db, suspendu, "Testeur Suspendu", Classe.seconde, etablissement)
    suspendu.statut = StatutCompte.suspendu

    for identifiant, etat in (("e2e.encadrant", EtatVerification.actif), ("e2e.attente", EtatVerification.en_attente)):
        encadrant = await _compte(db, identifiant, "Kafui", Role.encadreur, mot_de_passe)
        await preparer_encadreur(db, encadrant, Fonction.enseignant, etablissement, etat)

    visiteur = await _compte(db, "e2e.visiteur", "Edem", Role.visiteur, mot_de_passe)
    visiteur.email_confirme_le = visiteur.email_confirme_le or datetime.now(UTC)
    visiteur.consentement_le = visiteur.consentement_le or datetime.now(UTC)
    if await db.get(Visiteur, visiteur.id) is None:
        db.add(Visiteur(utilisateur_id=visiteur.id, ville="Lomé", region=Region.maritime, statut="Test",
                        charte_version=settings.version_charte))  # fmt: skip

    # Un super-administrateur par taille d'écran : un code TOTP ne sert qu'une fois par compte (anti-rejeu). Le journal
    # d'audit a les siens (spec 076) : deux connexions du même compte dans la même fenêtre de 30 s se gêneraient.
    for identifiant in (
        f"e2e.{usage}.{ecran}" for usage in ("admin", "journal") for ecran in ("telephone", "ordinateur")
    ):
        admin = await _compte(db, identifiant, "Sena", Role.admin, mot_de_passe)
        await preparer_collaborateur(db, admin, None, None)
        await _double_auth(db, admin, secret)
    await db.commit()


async def _comptes(mot_de_passe: str, secret: str) -> None:
    from app.db import SessionLocal, engine

    try:
        async with SessionLocal() as db:
            await semer(db, mot_de_passe, secret)
    finally:
        await engine.dispose()


def main() -> int:
    commande = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        verifier_la_base()
        if commande == "preparer":
            preparer()
        elif commande == "comptes":
            mot_de_passe, secret = os.environ.get("E2E_MOT_DE_PASSE"), os.environ.get("E2E_SECRET_TOTP")
            if not mot_de_passe or not secret:
                print("E2E_MOT_DE_PASSE et E2E_SECRET_TOTP sont requis.", file=sys.stderr)
                return 2
            asyncio.run(_comptes(mot_de_passe, secret))
        else:
            print("Usage : python -m app.seed_e2e preparer|comptes", file=sys.stderr)
            return 2
    except BaseRefusee:
        print(f"Refusé : la suite Playwright ne touche que la base locale « {BASE_E2E} ».", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
