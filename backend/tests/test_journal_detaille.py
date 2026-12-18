"""Journal d'audit détaillé (spec 076) : le contexte de chaque entrée, les filtres, la recherche et la fiche."""

import ast
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.journal import journaliser
from app.admin.journal_contexte import TYPES_AVEC_CONTEXTE, TYPES_SANS_CONTEXTE
from app.admin.models import Collaborateur, JournalAudit
from app.clubs.models import Adhesion, EtatAdhesion, EtatRattachement, Rattachement
from app.comptes.models import Utilisateur
from app.forums.models import Forum, VisibiliteForum
from app.genie_imhotep.models import Edition, EtatInscriptionGenie, Inscription
from app.referentiel.models import Etablissement, Iesg
from tests.conftest import Navigateur, connecter_admin, etablissement_de
from tests.photos import connecter, creer_article, soumettre

JOURNAL = "/api/admin/journal"

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def chef(client: TestClient, creer_collaborateur: Callable[..., Any]) -> Utilisateur:
    utilisateur = creer_collaborateur("chef", super_admin=True, double_auth=True)
    connecter_admin(client)
    return utilisateur


def ecrire(en_base: Callable[..., Any], action: str, auteur: Utilisateur | None = None, **champs: Any) -> UUID:
    """Une entrée du journal, comme l'API l'écrirait ; renvoie son identifiant."""

    async def inserer(db: AsyncSession) -> UUID:
        par = await db.get(Utilisateur, auteur.id) if auteur else None
        journaliser(db, action, par, **champs)
        await db.flush()
        return await db.scalar(select(JournalAudit.id).order_by(JournalAudit.id.desc()).limit(1))

    return en_base(inserer)


def lire(client: TestClient, **params: Any) -> dict[str, Any]:
    reponse = client.get(JOURNAL, params=params)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def par_action(client: TestClient, action: str) -> dict[str, Any]:
    evenements = lire(client, action=action)["evenements"]
    assert len(evenements) == 1, evenements
    return evenements[0]


def lieu(en_base: Callable[..., Any], etablissement_id: Any) -> dict[str, Any]:
    async def charger(db: AsyncSession) -> dict[str, Any]:
        etablissement = await db.get(Etablissement, etablissement_id)
        iesg = await db.get(Iesg, etablissement.iesg_id)
        return {"id": str(etablissement.id), "nom": etablissement.nom, "iesg": str(iesg.id), "dre": iesg.dre_code}

    return en_base(charger)


@pytest.fixture
def scene(
    chef: Utilisateur,
    en_base: Callable[..., Any],
    creer_eleve: Callable[..., Any],
    creer_encadreur: Callable[..., Any],
    creer_club: Callable[..., Any],
) -> dict[str, Any]:
    """Un club à Lomé (président Kofi, membre Ama, encadrant Afi) et un élève à Kara."""
    lome = etablissement_de(en_base, "grand-lome")
    kofi = creer_eleve("kofi", "Kofi du Lac", etablissement_id=lome, prenom="Kofi", nom="Agbeko")
    ama = creer_eleve("ama", "Ama du Golfe", etablissement_id=lome, prenom="Ama", nom="Mensah")
    afi = creer_encadreur("afi", etablissement_id=lome)
    yao = creer_eleve("yao", "Yao des Savanes", dre="kara", prenom="Yao", nom="Éklou")
    club = creer_club(kofi, "Club Santé Lumière")

    async def adherer(db: AsyncSession) -> UUID:
        adhesion = Adhesion(eleve_id=ama.id, club_id=club.id, etat=EtatAdhesion.active)
        db.add(adhesion)
        await db.flush()
        return adhesion.id

    adhesion = en_base(adherer)
    return {
        "lome": lieu(en_base, lome), "kara": lieu(en_base, etablissement_de(en_base, "kara")),
        "kofi": kofi, "ama": ama, "afi": afi, "yao": yao, "club": club, "adhesion": adhesion,
    }  # fmt: skip


# Le contexte -------------------------------------------------------------------------------------------------


def test_une_adhesion_validee_montre_l_eleve_son_etablissement_et_le_profil_de_l_auteur(
    client: TestClient, en_base: Callable[..., Any], scene: dict[str, Any]
) -> None:
    ecrire(
        en_base, "adhesion_validee", scene["afi"], cible_type="adhesion", cible_id=scene["adhesion"],
        perimetre="grand-lome",
    )  # fmt: skip

    entree = par_action(client, "adhesion_validee")

    assert entree["auteur_profil"] == "encadreur"
    assert entree["concerne"] == {
        "id": str(scene["ama"].id), "profil": "eleve", "libelle": "Ama Mensah", "identifiant": "ama",
        "pseudonyme": "Ama du Golfe", "efface": False,
    }  # fmt: skip
    assert entree["club"] == {"id": str(scene["club"].id), "nom": "Club Santé Lumière"}
    assert entree["etablissement"] == {"id": scene["lome"]["id"], "nom": scene["lome"]["nom"]}
    assert entree["iesg"]["id"] == scene["lome"]["iesg"]
    assert entree["dre"]["code"] == "grand-lome"
    assert entree["dre"]["nom"]


def test_chaque_type_de_cible_mene_a_son_etablissement(
    client: TestClient, en_base: Callable[..., Any], scene: dict[str, Any], creer_collaborateur: Callable[..., Any]
) -> None:
    lome, club = scene["lome"], scene["club"]

    async def objets(db: AsyncSession) -> dict[str, UUID]:
        forum = Forum(
            club_id=club.id,
            visibilite=VisibiliteForum.prive,
            titre="Hygiène",
            presentation="Parlons-en.",
            axe_code="sante-environnement",
        )
        edition = Edition(numero=3, annee_scolaire="2026-2027")
        db.add_all([forum, edition])
        await db.flush()
        inscription = Inscription(edition_id=edition.id, club_id=club.id, etat=EtatInscriptionGenie.brouillon)
        rattachement = Rattachement(encadreur_id=scene["afi"].id, club_id=club.id, etat=EtatRattachement.actif)
        db.add_all([inscription, rattachement])
        await db.flush()
        return {
            "forum": forum.id,
            "edition": edition.id,
            "inscription": inscription.id,
            "rattachement": rattachement.id,
        }

    ids = en_base(objets)
    collaboratrice = creer_collaborateur("rose")
    collaborateur_id = en_base(
        lambda db: db.scalar(select(Collaborateur.id).where(Collaborateur.utilisateur_id == collaboratrice.id))
    )
    ecrire(en_base, "encadreur_active", scene["afi"], cible_type="utilisateur", cible_id=scene["afi"].id)
    ecrire(en_base, "club_active", None, cible_type="club", cible_id=club.id)
    ecrire(en_base, "referentiel_modifie", None, cible_type="etablissement", cible_id=lome["id"])
    ecrire(en_base, "forum_cree", scene["kofi"], cible_type="forum", cible_id=ids["forum"])
    ecrire(en_base, "genie_inscription_envoyee", scene["kofi"], cible_type="genie_inscription",
           cible_id=ids["inscription"])  # fmt: skip
    ecrire(en_base, "rattachement_valide", scene["kofi"], cible_type="rattachement", cible_id=ids["rattachement"])
    ecrire(en_base, "genie_edition_creee", None, cible_type="genie_edition", cible_id=ids["edition"])
    ecrire(en_base, "droits_modifies", None, cible_type="collaborateur", cible_id=collaborateur_id)
    ecrire(en_base, "referentiel_cree", None, cible_type="iesg", cible_id=lome["iesg"], perimetre="grand-lome")
    ecrire(en_base, "referentiel_modifie", None, cible_type="dre", cible_id="kara", perimetre="kara")
    # Sans cible : l'établissement de l'auteur élève. Une cible libre (un bloc de réglages) ne casse rien.
    ecrire(en_base, "export_demande", scene["yao"])
    ecrire(en_base, "maintenance_activee", None, cible_type="etat_site", cible_id="maintenance")

    evenements = lire(client)["evenements"]
    par = {(e["action"], e["cible_type"]): e for e in evenements}

    def etablissement(action: str, cible_type: str | None) -> str | None:
        trouve = par[(action, cible_type)]["etablissement"]
        return trouve and trouve["id"]

    for cle in [("encadreur_active", "utilisateur"), ("club_active", "club"), ("forum_cree", "forum"),
                ("genie_inscription_envoyee", "genie_inscription"), ("rattachement_valide", "rattachement"),
                ("referentiel_modifie", "etablissement")]:  # fmt: skip
        assert etablissement(*cle) == lome["id"], cle
    assert par[("encadreur_active", "utilisateur")]["concerne"]["profil"] == "encadreur"
    assert par[("rattachement_valide", "rattachement")]["concerne"]["id"] == str(scene["afi"].id)
    assert par[("forum_cree", "forum")]["cible_libelle"] == "Hygiène"
    assert par[("club_active", "club")]["cible_libelle"] == "Club Santé Lumière"
    assert par[("referentiel_modifie", "etablissement")]["cible_libelle"] == lome["nom"]
    assert par[("genie_edition_creee", "genie_edition")]["cible_libelle"] == "3e édition"
    collaborateur = par[("droits_modifies", "collaborateur")]
    assert collaborateur["concerne"]["profil"] == "admin" and collaborateur["etablissement"] is None
    assert par[("referentiel_cree", "iesg")]["iesg"]["id"] == lome["iesg"]
    assert par[("referentiel_modifie", "dre")]["dre"]["code"] == "kara"
    assert par[("referentiel_modifie", "dre")]["cible_libelle"]
    assert etablissement("export_demande", None) == scene["kara"]["id"]
    sans_contexte = par[("maintenance_activee", "etat_site")]
    assert sans_contexte["concerne"] is None and sans_contexte["etablissement"] is None


def test_un_contenu_mene_a_son_auteur_et_a_son_titre(
    client: TestClient, chef: Utilisateur, scene: dict[str, Any]
) -> None:
    eleve = Navigateur(client)
    connecter(eleve, "ama")
    article = creer_article(eleve)
    soumettre(eleve, article["id"])

    entree = par_action(client, "article_soumis")

    assert entree["cible_libelle"] == "Le lavage des mains au lycée"
    assert entree["concerne"]["id"] == str(scene["ama"].id)
    assert entree["etablissement"]["id"] == scene["lome"]["id"]


def test_un_compte_efface_ne_montre_plus_de_nom(
    client: TestClient, en_base: Callable[..., Any], scene: dict[str, Any]
) -> None:
    ecrire(en_base, "inscription_eleve", scene["ama"], cible_type="utilisateur", cible_id=scene["ama"].id)
    en_base(lambda db: db.execute(text("UPDATE utilisateur SET statut = 'efface' WHERE identifiant = 'ama'")))
    inconnu = "0190d2c4-0000-7000-8000-000000000000"
    ecrire(en_base, "inscrit_suspendu", None, cible_type="utilisateur", cible_id=inconnu)

    efface = par_action(client, "inscription_eleve")["concerne"]
    introuvable = par_action(client, "inscrit_suspendu")["concerne"]

    assert efface["efface"] is True
    assert efface["libelle"] is None and efface["identifiant"] is None and efface["pseudonyme"] is None
    assert introuvable == {
        "id": inconnu, "profil": None, "libelle": None, "identifiant": None, "pseudonyme": None, "efface": False,
    }  # fmt: skip


def test_un_etablissement_absorbe_mene_a_celui_qui_l_a_absorbe(
    client: TestClient, en_base: Callable[..., Any], scene: dict[str, Any]
) -> None:
    absorbe = scene["kara"]["id"]
    en_base(
        lambda db: db.execute(
            text("UPDATE etablissement SET statut = 'inactif', fusionne_dans_id = :garde WHERE id = :absorbe"),
            {"garde": scene["lome"]["id"], "absorbe": absorbe},
        )
    )
    ecrire(en_base, "referentiel_modifie", None, cible_type="etablissement", cible_id=absorbe)

    entree = par_action(client, "referentiel_modifie")

    assert entree["etablissement"]["id"] == scene["lome"]["id"]
    assert lire(client, etablissement=scene["lome"]["id"], action="referentiel_modifie")["total"] == 1


def test_deux_fusions_de_suite_menent_au_dernier_etablissement_garde(
    client: TestClient, en_base: Callable[..., Any], scene: dict[str, Any]
) -> None:
    # Kara est absorbé par un relais, que Lomé absorbe ensuite : l'entrée de Kara mène à Lomé.
    kara, lome = scene["kara"]["id"], scene["lome"]["id"]
    relais = en_base(
        lambda db: db.scalar(
            select(Etablissement.id).where(Etablissement.id.not_in([kara, lome]), Etablissement.statut == "actif")
        )
    )
    fusionner = text("UPDATE etablissement SET statut = 'inactif', fusionne_dans_id = :garde WHERE id = :absorbe")
    en_base(lambda db: db.execute(fusionner, {"garde": relais, "absorbe": kara}))
    en_base(lambda db: db.execute(fusionner, {"garde": lome, "absorbe": relais}))
    ecrire(en_base, "referentiel_modifie", None, cible_type="etablissement", cible_id=kara)

    assert par_action(client, "referentiel_modifie")["etablissement"]["id"] == lome


def test_une_cible_mal_ecrite_n_a_pas_de_contexte_et_ne_casse_rien(
    client: TestClient, en_base: Callable[..., Any], chef: Utilisateur
) -> None:
    ecrire(en_base, "inscrit_suspendu", None, cible_type="utilisateur", cible_id="pas-un-uuid")

    entree = par_action(client, "inscrit_suspendu")

    assert entree["concerne"] is None and entree["etablissement"] is None


# Les filtres ------------------------------------------------------------------------------------------------


@pytest.fixture
def entrees(en_base: Callable[..., Any], scene: dict[str, Any]) -> dict[str, UUID]:
    return {
        "adhesion": ecrire(en_base, "adhesion_validee", scene["afi"], cible_type="adhesion",
                           cible_id=scene["adhesion"], perimetre="grand-lome", details={"club_id": str(scene["club"].id)}),
        "kara": ecrire(en_base, "inscription_eleve", scene["yao"], cible_type="utilisateur", cible_id=scene["yao"].id,
                       perimetre="kara"),
        "encadrant": ecrire(en_base, "encadreur_active", None, cible_type="utilisateur", cible_id=scene["afi"].id),
        "perimetre": ecrire(en_base, "semestre_cree", None, cible_type="semestre", cible_id="s1", perimetre="kara"),
        "automatique": ecrire(en_base, "compte_efface", None),
    }  # fmt: skip


def ids(corps: dict[str, Any]) -> set[str]:
    return {e["id"] for e in corps["evenements"]}


def test_filtrer_par_etablissement_iesg_et_dre(
    client: TestClient, scene: dict[str, Any], entrees: dict[str, UUID]
) -> None:
    lome, kara = scene["lome"], scene["kara"]

    assert ids(lire(client, etablissement=lome["id"])) == {str(entrees["adhesion"]), str(entrees["encadrant"])}
    assert ids(lire(client, iesg=kara["iesg"])) == {str(entrees["kara"])}
    # Une entrée sans établissement reste visible à sa DRE, par son périmètre.
    assert ids(lire(client, dre="kara")) == {str(entrees["kara"]), str(entrees["perimetre"])}
    # Une IESG d'une autre DRE : aucun résultat, sans erreur.
    assert lire(client, dre="kara", iesg=lome["iesg"])["total"] == 0


def test_filtrer_par_profil_de_l_auteur_et_de_la_personne_concernee(
    client: TestClient, entrees: dict[str, UUID]
) -> None:
    assert ids(lire(client, profil_auteur="eleve")) == {str(entrees["kara"])}
    assert ids(lire(client, profil_auteur="encadreur")) == {str(entrees["adhesion"])}
    sans_auteur = ids(lire(client, profil_auteur="aucun"))
    assert {str(entrees["encadrant"]), str(entrees["automatique"])} <= sans_auteur
    assert str(entrees["kara"]) not in sans_auteur
    assert ids(lire(client, profil_concerne="encadreur")) == {str(entrees["encadrant"])}
    assert client.get(JOURNAL, params={"profil_auteur": "inconnu"}).status_code == 422


def test_les_filtres_se_combinent_et_le_total_suit(
    client: TestClient, scene: dict[str, Any], entrees: dict[str, UUID]
) -> None:
    corps = lire(client, etablissement=scene["lome"]["id"], profil_concerne="eleve", par_page=1)
    assert corps["total"] == 1 and ids(corps) == {str(entrees["adhesion"])}
    assert lire(client, action=["adhesion_validee", "inscription_eleve"])["total"] == 2
    assert ids(lire(client, concerne=scene["ama"].id)) == {str(entrees["adhesion"])}
    assert ids(lire(client, club=scene["club"].id)) == {str(entrees["adhesion"])}
    assert ids(lire(client, cible_type="utilisateur", cible_id=str(scene["yao"].id))) == {str(entrees["kara"])}


@pytest.mark.parametrize(
    ("recherche", "attendue"),
    [
        ("mensah", "adhesion"),  # le nom de la personne concernée
        ("AMA DU GOLFE", "adhesion"),  # son pseudonyme, en majuscules
        ("eklou", "kara"),  # « Éklou », sans accent
        ("lumière", "adhesion"),  # le nom du club
        ("(yao)", "kara"),  # l'identifiant de l'auteur
    ],
)
def test_la_recherche_ignore_majuscules_et_accents(
    client: TestClient, entrees: dict[str, UUID], recherche: str, attendue: str
) -> None:
    assert str(entrees[attendue]) in ids(lire(client, q=recherche))


def test_la_recherche_trouve_un_etablissement_et_echappe_les_jokers(
    client: TestClient, scene: dict[str, Any], entrees: dict[str, UUID]
) -> None:
    assert str(entrees["adhesion"]) in ids(lire(client, q=scene["lome"]["nom"][:12]))
    assert lire(client, q="%%")["total"] == 0
    assert lire(client, q="a_b")["total"] == 0


def test_la_recherche_lit_les_valeurs_des_details_pas_leurs_cles(
    client: TestClient, en_base: Callable[..., Any], chef: Utilisateur
) -> None:
    entree = ecrire(en_base, "doublon_ecarte", chef, details={"motif": "homonymes à Sokodé", "avant": {"nom": "X"}})

    assert str(entree) in ids(lire(client, q="sokode"))
    assert lire(client, q="motif")["total"] == 0
    assert lire(client, q="avant")["total"] == 0


def test_une_recherche_trop_courte_ou_trop_longue_est_refusee(client: TestClient, chef: Utilisateur) -> None:
    courte = client.get(JOURNAL, params={"q": " a "})
    assert courte.status_code == 422
    assert courte.json()["detail"] == "Tape au moins 2 caractères pour chercher."
    assert client.get(JOURNAL, params={"q": "x" * 101}).status_code == 422


# La fiche ---------------------------------------------------------------------------------------------------


def test_la_fiche_montre_les_references_et_l_adresse_au_super_administrateur(
    client: TestClient, en_base: Callable[..., Any], scene: dict[str, Any]
) -> None:
    entree = ecrire(
        en_base, "adhesion_validee", scene["afi"], cible_type="adhesion", cible_id=scene["adhesion"],
        details={"club_id": str(scene["club"].id), "eleve_id": str(scene["ama"].id), "autre": "0190d2c4-0000-7000-8000-000000000001"},
        adresse_ip="41.207.1.2",
    )  # fmt: skip

    fiche = client.get(f"{JOURNAL}/{entree}").json()

    assert fiche["adresse_ip"] == "41.207.1.2"
    assert fiche["references"] == {str(scene["club"].id): "Club Santé Lumière", str(scene["ama"].id): "Ama Mensah"}
    assert fiche["concerne"]["libelle"] == "Ama Mensah"
    assert fiche["etablissement"]["id"] == scene["lome"]["id"]


def test_l_adresse_reseau_est_reservee_au_super_administrateur(
    client: TestClient, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any]
) -> None:
    creer_collaborateur("lecteur", droits={("journal", "consulter")}, double_auth=True)
    connecter_admin(client, "lecteur")
    entree = ecrire(en_base, "connexion", None, adresse_ip="41.207.1.2")

    fiche = client.get(f"{JOURNAL}/{entree}")

    assert fiche.status_code == 200, fiche.text
    assert fiche.json()["adresse_ip"] is None
    assert "adresse_ip" not in lire(client)["evenements"][0]


def test_une_entree_inconnue_repond_404(client: TestClient, chef: Utilisateur) -> None:
    reponse = client.get(f"{JOURNAL}/0190d2c4-0000-7000-8000-000000000000")
    assert reponse.status_code == 404
    assert reponse.json()["detail"] == "Cette opération n'existe pas."


def test_la_fiche_exige_le_droit_et_le_perimetre_national(
    client: TestClient, en_base: Callable[..., Any], creer_collaborateur: Callable[..., Any]
) -> None:
    entree = ecrire(en_base, "connexion", None)
    creer_collaborateur("sans", droits={("inscrits", "consulter")}, double_auth=True)
    creer_collaborateur("region", droits={("journal", "consulter")}, perimetre_dre="kara", double_auth=True)

    for identifiant in ("sans", "region"):
        connecter_admin(client, identifiant)
        assert client.get(f"{JOURNAL}/{entree}").status_code == 403, identifiant
        assert client.get(JOURNAL, params={"q": "jean"}).status_code == 403, identifiant


def test_lire_le_journal_ne_l_ecrit_pas(
    client: TestClient, en_base: Callable[..., Any], entrees: dict[str, UUID]
) -> None:
    avant = en_base(lambda db: db.scalar(select(func.count()).select_from(JournalAudit)))
    lire(client, q="mensah")
    client.get(f"{JOURNAL}/{entrees['adhesion']}")
    assert en_base(lambda db: db.scalar(select(func.count()).select_from(JournalAudit))) == avant


# Couverture --------------------------------------------------------------------------------------------------


def _cibles_du_code() -> set[str]:
    """Chaque `cible_type="…"` écrit par l'API, plus les types du référentiel (passés par une variable)."""
    trouves = {"dre", "iesg", "etablissement", "axe", "type_activite"}
    for fichier in Path("app").rglob("*.py"):
        for noeud in ast.walk(ast.parse(fichier.read_text())):
            if isinstance(noeud, ast.keyword) and noeud.arg == "cible_type" and isinstance(noeud.value, ast.Constant):
                trouves.add(noeud.value.value)
    return trouves - {None}


def test_chaque_type_de_cible_a_sa_regle() -> None:
    cibles = _cibles_du_code()
    assert len(cibles) > 30
    assert cibles - TYPES_AVEC_CONTEXTE - TYPES_SANS_CONTEXTE == set()
    assert not TYPES_AVEC_CONTEXTE & TYPES_SANS_CONTEXTE
