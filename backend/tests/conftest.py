import asyncio
import os
from collections.abc import Awaitable, Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from argon2 import PasswordHasher
from sqlalchemy import delete, make_url, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

# Toujours cette base locale, jamais celle de l'environnement : les tests effacent toutes ses données.
# En parallèle (pytest -n), chaque processus a sa propre base : sosclub_test_gw0, sosclub_test_gw1…
PROCESSUS = os.environ.get("PYTEST_XDIST_WORKER")
URL_BASE_TEST = "postgresql+asyncpg://sosclub@127.0.0.1:5435/sosclub_test" + (f"_{PROCESSUS}" if PROCESSUS else "")
os.environ["DATABASE_URL"] = URL_BASE_TEST

from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from app.admin.roles import charger_roles
from app.cartes.models import TypeCarte
from app.cartes.service import delivrer
from app.comptes import motdepasse
from app.comptes.models import Role, Utilisateur
from app.comptes.motdepasse import hacher
from app.db import Base
from app.eleves import pseudonyme
from app.eleves.models import Classe, Eleve
from app.main import app
from app.points import bareme
from app.rapports.models import charger_types
from app.referentiel.chargement import charger
from app.referentiel.models import Dre, Etablissement, Iesg

MOT_DE_PASSE = "mot-de-passe-de-test"
# Argon2 coûte environ 0,1 s par compte créé puis connecté : voulu en production, inutile en test. Mêmes algorithme et
# format (argon2id), paramètres minimaux ; le test du rehachage garde une empreinte d'autres paramètres.
motdepasse._hacheur = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
# NullPool : chaque appel ouvre sa connexion, car asyncio.run crée une nouvelle boucle à chaque fois.
moteur_test = create_async_engine(URL_BASE_TEST, poolclass=NullPool)


async def _recreer_base() -> None:
    url = make_url(URL_BASE_TEST)
    moteur_admin = create_async_engine(url.set(database="sosclub"), isolation_level="AUTOCOMMIT", poolclass=NullPool)
    async with moteur_admin.connect() as connexion:
        await connexion.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
        await connexion.execute(text(f'CREATE DATABASE "{url.database}"'))
    await moteur_admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def base_de_test() -> None:
    asyncio.run(_recreer_base())
    configuration = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    command.upgrade(configuration, "head")
    # L'aller et le retour : une migration qui ne sait pas revenir en arrière fait échouer les tests. Vérifié une
    # fois : en série, ou par le premier processus en parallèle.
    if PROCESSUS in (None, "gw0"):
        command.downgrade(configuration, "base")
        command.upgrade(configuration, "head")


async def _vider_tables() -> None:
    tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    async with moteur_test.begin() as connexion:
        await connexion.execute(text(f"TRUNCATE {tables} CASCADE"))
        # Les DRE, IESG et axes de l'annuaire : les périmètres des collaborateurs en ont besoin (spec 016).
        await connexion.run_sync(lambda c: charger(c, etablissements=False))
        # Le barème initial (spec 017) : chaque gain de points y lit son montant.
        await connexion.run_sync(bareme.charger)
        # Les types d'activité des rapports (spec 038).
        await connexion.run_sync(charger_types)
        # Les rôles d'origine de l'équipe (spec 059).
        await connexion.run_sync(charger_roles)


async def _charger_annuaire() -> None:
    async with moteur_test.begin() as connexion:
        await connexion.run_sync(charger)


@pytest.fixture(autouse=True)
def tables_vides() -> None:
    asyncio.run(_vider_tables())


@pytest.fixture(autouse=True)
def dossier_fichiers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Chaque test écrit ses fichiers (spec 024) dans un dossier temporaire, jamais dans backend/var."""
    from app.config import settings

    dossier = tmp_path / "fichiers"
    monkeypatch.setattr(settings, "dossier_fichiers", dossier)
    return dossier


@pytest.fixture
def annuaire() -> None:
    """Charge en plus les établissements de l'annuaire (838 lignes)."""
    asyncio.run(_charger_annuaire())


@pytest.fixture(autouse=True)
def sans_purge_activite(monkeypatch: pytest.MonkeyPatch) -> None:
    """La purge du suivi d'activité (spec 051) part au démarrage de l'API : elle effacerait le sel ou les recherches
    d'un jour fixé par le test pendant qu'il tourne. Ses propres tests l'appellent directement."""
    import app.main

    async def rien() -> None:
        return None

    monkeypatch.setattr(app.main, "purger_activite_regulierement", rien)
    # De même, la vérification des places (spec 079) changerait l'état préparé par un test.
    monkeypatch.setattr(app.main, "verifier_places_regulierement", rien)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def en_base() -> Callable[[Callable[[AsyncSession], Awaitable[Any]]], Any]:
    """Exécute une fonction asynchrone sur la base de test, dans une transaction validée."""

    def executer(fonction: Callable[[AsyncSession], Awaitable[Any]]) -> Any:
        async def _executer() -> Any:
            async with AsyncSession(moteur_test, expire_on_commit=False) as db:
                resultat = await fonction(db)
                await db.commit()
                return resultat

        return asyncio.run(_executer())

    return executer


@pytest.fixture
def creer_utilisateur(en_base: Callable[..., Any]) -> Callable[..., Utilisateur]:
    def creer(
        identifiant: str = "jeank",
        role: Role = Role.eleve,
        email: str | None = None,
        mot_de_passe: str = MOT_DE_PASSE,
        **champs: Any,
    ) -> Utilisateur:
        async def inserer(db: AsyncSession) -> Utilisateur:
            utilisateur = Utilisateur(
                identifiant=identifiant,
                role=role,
                email=email,
                prenom=champs.pop("prenom", "Jean"),
                nom=champs.pop("nom", "Kodjo"),
                mot_de_passe_hash=await hacher(mot_de_passe),
                **champs,
            )
            db.add(utilisateur)
            return utilisateur

        return en_base(inserer)

    return creer


def etablissement_de(en_base: Callable[..., Any], dre: str) -> Any:
    """Un établissement de la DRE demandée, pris dans l'annuaire chargé."""
    return en_base(
        lambda db: db.scalar(
            select(Etablissement.id)
            .join(Iesg, Iesg.id == Etablissement.iesg_id)
            .join(Dre, Dre.code == Iesg.dre_code)
            .where(Dre.code == dre)
            .order_by(Etablissement.nom)
            .limit(1)
        )
    )


async def quitter_les_clubs(db: AsyncSession, eleve_id: Any) -> None:
    """Retire l'adhésion donnée d'office par la marque `eleves_membres`, pour en écrire une autre ou n'en avoir aucune."""
    from app.clubs.models import Adhesion

    await db.execute(delete(Adhesion).where(Adhesion.eleve_id == eleve_id))


@pytest.fixture
def creer_eleve(
    annuaire: None,
    en_base: Callable[..., Any],
    creer_utilisateur: Callable[..., Utilisateur],
    request: pytest.FixtureRequest,
) -> Callable[..., Utilisateur]:
    """Un élève avec son profil (spec 017) dans un établissement de la DRE demandée, dans le délai de sa fiche (15
    jours). Il n'est pas membre d'un club, sauf dans un test marqué `eleves_membres` (spec 053) : son adhésion est
    alors validée dans le club de son établissement, en constitution, ou actif avec l'argument « actif »."""
    from app.clubs import activation
    from app.clubs.models import Adhesion, EtatAdhesion, EtatClub

    marque = request.node.get_closest_marker("eleves_membres")

    def creer(
        identifiant: str = "eleve1",
        affiche: str = "Ama du Golfe",
        dre: str = "grand-lome",
        classe: Classe = Classe.seconde,
        etablissement_id: Any = None,
        **noms: str,
    ) -> Utilisateur:
        """`noms` : `prenom` et `nom` du compte, « Jean Kodjo » par défaut."""
        utilisateur = creer_utilisateur(identifiant, Role.eleve, **noms)
        lieu = etablissement_id or etablissement_de(en_base, dre)

        async def inserer(db: AsyncSession) -> None:
            db.add(
                Eleve(
                    utilisateur_id=utilisateur.id,
                    pseudonyme=affiche,
                    pseudonyme_normalise=pseudonyme.cle(affiche),
                    classe=classe,
                    etablissement_id=lieu,
                    charte_version="test",
                )
            )
            await db.flush()
            # Spec 040 : comme à l'inscription, l'élève a sa carte membre.
            await delivrer(db, utilisateur.id, TypeCarte.membre)
            if marque is not None:
                club = await activation.club_de(db, lieu)
                if "actif" in marque.args:
                    club.etat = EtatClub.actif
                db.add(Adhesion(eleve_id=utilisateur.id, club_id=club.id, etat=EtatAdhesion.active))

        en_base(inserer)
        return utilisateur

    return creer


# Espace administrateur (spec 015) ----------------------------------------------------------------------------

SECRET_TOTP = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


@pytest.fixture
def creer_collaborateur(
    en_base: Callable[..., Any], creer_utilisateur: Callable[..., Utilisateur]
) -> Callable[..., Any]:
    """Un compte admin et son profil de collaborateur. `double_auth=True` active une double authentification
    dont le secret est SECRET_TOTP."""
    from app.admin.models import Collaborateur, DoubleAuth, Permission
    from app.config import settings

    def creer(
        identifiant: str = "chef",
        email: str | None = None,
        *,
        super_admin: bool = False,
        droits: set[tuple[str, str]] | None = None,
        perimetre_dre: str | None = None,
        fin_acces: Any = None,
        double_auth: bool = False,
    ) -> Utilisateur:
        utilisateur = creer_utilisateur(identifiant, Role.admin, email=email or f"{identifiant}@aimes.tg")

        async def inserer(db: AsyncSession) -> None:
            collaborateur = Collaborateur(
                utilisateur_id=utilisateur.id,
                email=utilisateur.email,
                prenom=utilisateur.prenom,
                nom=utilisateur.nom,
                super_admin=super_admin,
                perimetre_dre=perimetre_dre,
                fin_acces=fin_acces,
            )
            db.add(collaborateur)
            await db.flush()
            for module, action in droits or set():
                db.add(Permission(collaborateur_id=collaborateur.id, module=module, action=action))
            if double_auth:
                from datetime import UTC, datetime

                db.add(
                    DoubleAuth(
                        utilisateur_id=utilisateur.id,
                        secret_chiffre=settings.fernet().encrypt(SECRET_TOTP.encode()).decode(),
                        active_le=datetime.now(UTC),
                    )
                )

        en_base(inserer)
        return utilisateur

    return creer


@pytest.fixture
def valider_demandes(en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any]) -> Callable[..., int]:
    """Décide, comme un super-administrateur, les demandes en cours (spec 079) : toutes, ou celles d'un type. Renvoie
    le nombre de demandes décidées."""
    from app.admin.dependances import Acces
    from app.admin.models import Collaborateur
    from app.validations import service
    from app.validations.models import DemandeValidation, EtatDemande, TypeDemande

    valideur: list[Utilisateur] = []

    def decider(
        type: TypeDemande | None = None,
        *,
        valider: bool = True,
        motif: str | None = None,
        sortir_du_classement: bool = False,
    ) -> int:
        if not valideur:
            valideur.append(creer_collaborateur("valideur.demandes", super_admin=True))

        async def _decider(db: AsyncSession) -> int:
            utilisateur = await db.get(Utilisateur, valideur[0].id)
            collaborateur = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == valideur[0].id))
            assert utilisateur is not None and collaborateur is not None
            acces = Acces(utilisateur, collaborateur, set(), double_auth_active=True)
            requete = select(DemandeValidation.id, DemandeValidation.version).where(
                DemandeValidation.etat == EtatDemande.en_cours
            )
            if type is not None:
                requete = requete.where(DemandeValidation.type == type)
            demandes = (await db.execute(requete.order_by(DemandeValidation.cree_le))).all()
            for demande_id, version in demandes:
                motif_decision = motif or ("Validé." if valider else "Refusé.")
                decision = service.Decision(valider, version, motif_decision, sortir_du_classement)
                await service.decider(db, acces, demande_id, decision, None)
            return len(demandes)

        return en_base(_decider)

    return decider


def code_totp(decalage: int = 0) -> str:
    import time

    import pyotp

    return pyotp.TOTP(SECRET_TOTP).at(time.time() + decalage * 30)


def connecter_admin(client: TestClient, identifiant: str = "chef") -> Any:
    """Connexion complète : mot de passe, puis code si la double authentification est active."""
    reponse = client.post("/api/comptes/connexion", json={"identifiant": identifiant, "mot_de_passe": MOT_DE_PASSE})
    corps = reponse.json()
    if reponse.status_code == 200 and corps.get("etape") == "code":
        reponse = client.post("/api/comptes/connexion/code", json={"jeton": corps["jeton"], "code": code_totp()})
    return reponse


class Navigateur:
    """Un second navigateur : le même client de test (la même boucle d'événements que la base), avec ses propres
    cookies. Deux TestClient distincts se partageraient mal les connexions de l'API."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.cookies: list[Any] = []

    def request(self, methode: str, url: str, **options: Any) -> Any:
        pot = self.client.cookies.jar
        ceux_du_client = list(pot)
        pot.clear()
        for cookie in self.cookies:
            pot.set_cookie(cookie)
        try:
            return self.client.request(methode, url, **options)
        finally:
            self.cookies = list(pot)
            pot.clear()
            for cookie in ceux_du_client:
                pot.set_cookie(cookie)

    def get(self, url: str, **options: Any) -> Any:
        return self.request("GET", url, **options)

    def post(self, url: str, **options: Any) -> Any:
        return self.request("POST", url, **options)

    def put(self, url: str, **options: Any) -> Any:
        return self.request("PUT", url, **options)

    def delete(self, url: str, **options: Any) -> Any:
        return self.request("DELETE", url, **options)

    def patch(self, url: str, **options: Any) -> Any:
        return self.request("PATCH", url, **options)


VERIFICATION_CLUBS = {
    ("tableau_de_bord", "consulter"),
    ("clubs", "consulter"),
    ("clubs", "approuver"),
}


@pytest.fixture
def verificateur_clubs(client: TestClient, creer_collaborateur: Callable[..., Any]) -> TestClient:
    """Un collaborateur national qui peut lire et décider les clubs, double authentification faite."""
    creer_collaborateur("verif.clubs", droits=VERIFICATION_CLUBS, double_auth=True)
    connecter_admin(client, "verif.clubs")
    return client


# Clubs, affiliations et rattachements (spec 020) --------------------------------------------------------------


@pytest.fixture
def creer_club(en_base: Callable[..., Any]) -> Callable[..., Any]:
    """Un club actif présidé par `president`, dans l'établissement de ce dernier, avec l'adhésion active du
    président (membre de droit, spec 020). `etat` permet un club en attente ou refusé, sans adhésion."""
    from datetime import UTC, datetime

    from app.clubs.models import Adhesion, Club, EtatAdhesion, EtatClub

    def creer(president: Utilisateur, nom: str = "Club Santé Test", etat: EtatClub = EtatClub.actif) -> Club:
        async def inserer(db: AsyncSession) -> Club:
            eleve = await db.get(Eleve, president.id)
            assert eleve is not None, "le président doit être un élève"
            actif = etat is EtatClub.actif
            # Le club en constitution d'un test marqué `eleves_membres` devient celui-ci, avec ses membres.
            existant = await db.scalar(
                select(Club).where(
                    Club.etablissement_id == eleve.etablissement_id,
                    Club.president_id.is_(None),
                    Club.etat.in_((EtatClub.en_constitution, EtatClub.actif)),
                )
            )
            if existant is not None and etat is not EtatClub.refuse:
                existant.nom, existant.nom_normalise = nom, nom.lower()
                existant.etat, existant.actif_le = etat, datetime.now(UTC) if actif else None
                existant.demandeur_id, existant.president_id = president.id, president.id if actif else None
                if not actif:
                    return existant
                if not await db.scalar(
                    select(Adhesion.id).where(Adhesion.eleve_id == president.id, Adhesion.etat == EtatAdhesion.active)
                ):
                    db.add(Adhesion(eleve_id=president.id, club_id=existant.id, etat=EtatAdhesion.active))
                return existant
            club = Club(
                etablissement_id=eleve.etablissement_id,
                nom=nom,
                nom_normalise=nom.lower(),
                demandeur_id=president.id,
                president_id=president.id if actif else None,
                etat=etat,
                motif_refus="Refus de test." if etat is EtatClub.refuse else None,
                actif_le=datetime.now(UTC) if actif else None,
                encadreurs_associes=[],
            )
            db.add(club)
            await db.flush()
            if actif:
                db.add(Adhesion(eleve_id=president.id, club_id=club.id, etat=EtatAdhesion.active))
            return club

        return en_base(inserer)

    return creer


@pytest.fixture
def creer_encadreur(
    annuaire: None, en_base: Callable[..., Any], creer_utilisateur: Callable[..., Utilisateur]
) -> Callable[..., Utilisateur]:
    """Un encadrant (spec 018), actif par défaut, dans un établissement de la DRE demandée."""
    from app.encadreurs.models import Encadreur, EtatVerification, Fonction

    def creer(
        identifiant: str = "encadreur1",
        dre: str = "grand-lome",
        etablissement_id: Any = None,
        etat: EtatVerification = EtatVerification.actif,
    ) -> Utilisateur:
        utilisateur = creer_utilisateur(identifiant, Role.encadreur, email=f"{identifiant}@ecole.tg")
        lieu = etablissement_id or etablissement_de(en_base, dre)

        async def inserer(db: AsyncSession) -> None:
            db.add(
                Encadreur(
                    utilisateur_id=utilisateur.id,
                    etablissement_id=lieu,
                    fonction=Fonction.enseignant,
                    etat=etat,
                    charte_version="test",
                )
            )
            if etat is EtatVerification.actif:
                await db.flush()
                # Spec 040 : comme à l'activation, l'encadreur vérifié a sa carte.
                await delivrer(db, utilisateur.id, TypeCarte.encadreur)

        en_base(inserer)
        return utilisateur

    return creer
