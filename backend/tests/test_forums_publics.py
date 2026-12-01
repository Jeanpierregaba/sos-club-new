"""Forums publics (spec 058) : modération de chaque message, +30 à l'ouverture, cycle de vie, migration."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid7

import pytest
from alembic.util import CommandError
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from app.admin.dependances import Acces
from app.admin.models import Collaborateur
from app.clubs.models import Club, EtatClub
from app.comptes.models import Utilisateur
from app.forums import messages_prives
from app.forums.models import Forum, ForumMessage
from app.forums.schemas import MessageEntree
from app.moderation import decisions
from app.moderation.models import Contenu
from app.points.models import LigneBareme, MouvementPoints
from tests.conftest import moteur_test
from tests.espace_club import MODERATION
from tests.forums import (
    ADMIN,
    CLUB,
    MES,
    PUBLICS,
    SUJET,
    avis,
    connecter,
    contenu_du_forum,
    decider,
    dire,
    ecrire,
    equipe,
    exclure,
    journal,
    lire,
    ouvrir,
    publier,
    rattacher,
    retirer,
    scene,
    signaler,
)
from tests.test_ouverture_migration import configuration

pytestmark = pytest.mark.usefixtures("annuaire")


@pytest.fixture
def s(
    client: TestClient, creer_eleve: Any, creer_club: Any, creer_encadreur: Any, creer_collaborateur: Any, en_base: Any
) -> dict[str, Any]:
    s = scene(client, creer_eleve, creer_club, creer_encadreur, creer_collaborateur, en_base)
    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.id == s["membre"].id).values(nom="Nomsecret", prenom="Prenomsecret")
        )
    )
    return s


def gains(en_base: Any, utilisateur_id: Any, action: str | None = "encadreur.sujet_forum") -> list[int]:
    requete = select(MouvementPoints.montant).where(MouvementPoints.utilisateur_id == utilisateur_id)
    if action:
        requete = requete.where(MouvementPoints.action == action)
    return list(en_base(lambda db: db.scalars(requete)))


def soumettre(s: Any, forum_id: str) -> Any:
    version = s["nav_encadreur"].get(f"{MES}/{forum_id}").json()["version"]
    return s["nav_encadreur"].post(f"{MES}/{forum_id}/soumettre", json={"version": version})


def depublier(s: Any, contenu_id: str) -> Any:
    return decider(s["admin"], contenu_id, "depublier", "Contraire à la charte du site.")


# Le forum ---------------------------------------------------------------------------------------------------------


def test_un_forum_public_attend_l_equipe_puis_rapporte_trente_points(s: Any, en_base: Any, client: TestClient) -> None:
    forum = publier(s, en_base)
    assert gains(en_base, s["encadreur"].id) == [30]
    # Un forum ne rapporte rien à la part du club d'un élève, ni à personne d'autre.
    assert gains(en_base, s["membre"].id, "encadreur.sujet_forum") == []
    [notification] = avis(en_base, s["membre"].id, "forum_ouvert")
    assert notification.lien == f"/forums/{forum}"
    assert avis(en_base, s["exterieur"].id, "forum_ouvert") == []
    assert s["nav_encadreur"].get(f"{MES}/{forum}").json()["etat_contenu"] == "publie"


def test_le_gain_reste_unique_apres_un_retrait_et_une_nouvelle_approbation(s: Any, en_base: Any, client: Any) -> None:
    forum = publier(s, en_base)
    contenu = contenu_du_forum(en_base, forum)
    assert depublier(s, contenu).status_code == 200
    assert client.get(f"{PUBLICS}/{forum}").status_code == 404
    assert client.get(PUBLICS).json()["total"] == 0
    assert s["nav_encadreur"].get(f"{MES}/{forum}").json()["motif_decision"] == "Contraire à la charte du site."
    version = s["nav_encadreur"].get(f"{MES}/{forum}").json()["version"]
    assert s["nav_encadreur"].put(f"{MES}/{forum}", json=SUJET | {"version": version}).status_code == 200
    assert soumettre(s, forum).status_code == 200
    assert decider(s["admin"], contenu, "approuver").status_code == 200
    assert client.get(f"{PUBLICS}/{forum}").status_code == 200
    assert gains(en_base, s["encadreur"].id) == [30]


def test_deux_forums_recompenses_par_mois(s: Any, en_base: Any) -> None:
    for i in range(3):
        publier(s, en_base, titre=f"Un forum public, le {i}")
    assert gains(en_base, s["encadreur"].id) == [30, 30]
    # Le mois suivant, le compteur repart : les gains de ce mois passent au précédent.
    en_base(lambda db: db.execute(update(MouvementPoints).values(cree_le=MouvementPoints.cree_le - timedelta(days=32))))
    publier(s, en_base, titre="Le forum du mois suivant")
    assert gains(en_base, s["encadreur"].id) == [30, 30, 30]


def test_ni_un_forum_prive_ni_un_message_ne_rapporte(s: Any, en_base: Any) -> None:
    prive = ouvrir(s["nav_encadreur"])["id"]
    public = publier(s, en_base)
    avant = {cible: gains(en_base, s[cible].id, None) for cible in ("membre", "encadreur")}
    for nav in (s["nav_membre"], s["nav_encadreur"]):
        dire(nav, CLUB, prive)
        message = dire(nav, PUBLICS, public, f"Message {nav is s['nav_membre']}")
        assert decider(s["admin"], message, "approuver").status_code == 200
    assert {cible: gains(en_base, s[cible].id, None) for cible in ("membre", "encadreur")} == avant


def test_l_action_est_en_service_et_les_autres_non(en_base: Any, s: Any) -> None:
    lignes = en_base(
        lambda db: db.execute(
            select(LigneBareme.code, LigneBareme.en_service).where(
                LigneBareme.code.in_(["encadreur.sujet_forum", "encadreur.discussion", "encadreur.reponse_utile"])
            )
        )
    )
    assert dict(lignes.all()) == {
        "encadreur.sujet_forum": True,
        "encadreur.discussion": False,
        "encadreur.reponse_utile": False,
    }


def test_un_forum_a_corriger_se_corrige(s: Any, en_base: Any) -> None:
    forum = ouvrir(s["nav_encadreur"], "public")
    soumettre(s, forum["id"])
    contenu = contenu_du_forum(en_base, forum["id"])
    assert decider(s["admin"], contenu, "corriger", "Précise le titre du forum.").status_code == 200
    vu = s["nav_encadreur"].get(f"{MES}/{forum['id']}").json()
    assert (vu["etat_contenu"], vu["motif_decision"]) == ("a_corriger", "Précise le titre du forum.")
    corps = SUJET | {"titre": "Un titre plus précis", "version": vu["version"]}
    assert s["nav_encadreur"].put(f"{MES}/{forum['id']}", json=corps).status_code == 200
    soumettre(s, forum["id"])
    assert decider(s["admin"], contenu, "approuver").status_code == 200
    assert s["nav_encadreur"].get(f"{PUBLICS}/{forum['id']}").json()["titre"] == "Un titre plus précis"


def test_une_revision_laisse_l_ancienne_version_en_ligne(s: Any, en_base: Any, client: TestClient) -> None:
    forum = publier(s, en_base)
    version = s["nav_encadreur"].get(f"{MES}/{forum}").json()["version"]
    corps = SUJET | {"titre": "Un autre titre de forum", "version": version}
    assert s["nav_encadreur"].put(f"{MES}/{forum}", json=corps).status_code == 200
    assert client.get(f"{PUBLICS}/{forum}").json()["titre"] == SUJET["titre"]
    soumettre(s, forum)
    assert client.get(f"{PUBLICS}/{forum}").json()["titre"] == SUJET["titre"]
    decider(s["admin"], contenu_du_forum(en_base, forum), "approuver")
    assert client.get(f"{PUBLICS}/{forum}").json()["titre"] == "Un autre titre de forum"
    assert len(avis(en_base, s["membre"].id, "forum_ouvert")) == 1


def test_seul_un_brouillon_se_supprime(s: Any, en_base: Any) -> None:
    forum = ouvrir(s["nav_encadreur"], "public")
    supprimer = lambda i, v: s["nav_encadreur"].delete(f"{MES}/{i}", params={"version": v})
    assert supprimer(forum["id"], forum["version"] + 1).status_code == 409
    assert supprimer(forum["id"], forum["version"]).status_code == 204
    assert en_base(lambda db: db.scalar(select(Contenu.id).where(Contenu.type == "forum"))) is None
    publie = publier(s, en_base)
    assert supprimer(publie, s["nav_encadreur"].get(f"{MES}/{publie}").json()["version"]).status_code == 409
    prive = ouvrir(s["nav_encadreur"])
    assert supprimer(prive["id"], prive["version"]).status_code == 409


def test_au_plus_trois_forums_publics_en_attente(s: Any) -> None:
    for i in range(3):
        assert soumettre(s, ouvrir(s["nav_encadreur"], "public", titre=f"Forum numéro {i}")["id"]).status_code == 200
    assert soumettre(s, ouvrir(s["nav_encadreur"], "public")["id"]).status_code in (409, 429)


def test_un_privé_ne_se_soumet_pas(s: Any) -> None:
    assert soumettre(s, ouvrir(s["nav_encadreur"])["id"]).status_code == 409


# Les messages -----------------------------------------------------------------------------------------------------


def test_un_message_ne_se_lit_qu_apres_l_approbation(s: Any, en_base: Any, client: TestClient) -> None:
    forum = publier(s, en_base)
    message = dire(s["nav_membre"], PUBLICS, forum, "Un message <i>public</i>")
    for nav in (client, s["nav_president"], s["nav_encadreur"], s["nav_membre"]):
        assert nav.get(f"{PUBLICS}/{forum}/messages").json()["messages"] == []
    miens = s["nav_membre"].get(f"{PUBLICS}/{forum}/mes-messages")
    assert [(m["id"], m["etat"]) for m in miens.json()] == [(message, "en_attente")]
    assert miens.headers["cache-control"] == "no-store"
    assert s["nav_president"].get(f"{PUBLICS}/{forum}/mes-messages").json() == []
    assert decider(s["admin"], message, "approuver").status_code == 200
    lu = client.get(f"{PUBLICS}/{forum}/messages")
    [vu] = lu.json()["messages"]
    assert vu["texte"] == "Un message <i>public</i>"
    assert vu["signature"] == {
        "profil": "eleve",
        "nom": "Ama du Golfe",
        "fonction": None,
        "club": "Club Santé du Lycée",
    }
    assert "secret" not in lu.text
    assert str(s["membre"].id) not in lu.text
    assert s["nav_membre"].get(f"{PUBLICS}/{forum}/mes-messages").json() == []
    assert client.get(f"{PUBLICS}/{forum}").json()["messages"] == 1


def test_un_eleve_choisit_de_ne_pas_montrer_son_club(s: Any, en_base: Any, client: TestClient) -> None:
    forum = publier(s, en_base)
    decider(s["admin"], dire(s["nav_membre"], PUBLICS, forum, afficher_club=False), "approuver")
    assert lire(client, PUBLICS, forum)[0]["signature"]["club"] is None


def test_un_message_refuse_donne_son_motif_a_son_auteur(s: Any, en_base: Any) -> None:
    forum = publier(s, en_base)
    message = dire(s["nav_membre"], PUBLICS, forum)
    assert decider(s["admin"], message, "refuser", "Hors du sujet de ce forum.").status_code == 200
    [mien] = s["nav_membre"].get(f"{PUBLICS}/{forum}/mes-messages").json()
    assert (mien["etat"], mien["motif"]) == ("refuse", "Hors du sujet de ce forum.")
    assert lire(s["nav_president"], PUBLICS, forum) == []


def test_un_double_envoi_et_les_plafonds_du_jour(s: Any, en_base: Any) -> None:
    forum = publier(s, en_base)
    premier, second = (ecrire(s["nav_membre"], PUBLICS, forum, "Salut") for _ in range(2))
    assert (premier.status_code, second.status_code) == (201, 200)
    assert premier.json()["id"] == second.json()["id"]
    # Trois messages en attente au plus.
    dire(s["nav_membre"], PUBLICS, forum, "Deux")
    dire(s["nav_membre"], PUBLICS, forum, "Trois")
    assert ecrire(s["nav_membre"], PUBLICS, forum, "Quatre").status_code in (409, 429)
    en_base(
        lambda db: db.execute(
            update(Contenu).where(Contenu.type == "message_forum").values(etat="refuse", version_travail_id=None)
        )
    )

    parent = UUID(contenu_du_forum(en_base, forum))

    async def remplir(db: Any) -> None:
        for _ in range(17):
            db.add(
                Contenu(
                    id=uuid7(), type="message_forum", auteur_id=s["membre"].id, etat="refuse", parent_id=parent,
                    cree_le=datetime.now(UTC),
                )
            )  # fmt: skip

    en_base(remplir)
    refus = ecrire(s["nav_membre"], PUBLICS, forum, "Un de trop")
    assert refus.status_code == 429


def test_une_reponse_approuvee_previent_l_auteur(s: Any, en_base: Any, client: TestClient) -> None:
    forum = publier(s, en_base)
    origine = dire(s["nav_membre"], PUBLICS, forum)
    # On ne répond pas à un message que personne ne peut lire.
    assert ecrire(s["nav_president"], PUBLICS, forum, "Oui", reponse_a=origine).status_code == 409
    decider(s["admin"], origine, "approuver")
    reponse = dire(s["nav_president"], PUBLICS, forum, "Bonne idée", reponse_a=origine)
    assert avis(en_base, s["membre"].id, "forum_reponse") == []
    decider(s["admin"], reponse, "approuver")
    [notification] = avis(en_base, s["membre"].id, "forum_reponse")
    assert notification.lien == f"/forums/{forum}"
    assert [m["reponse_a"] for m in lire(client, PUBLICS, forum)] == [None, origine]
    # L'origine retirée, la réponse reste, sans renvoi.
    assert s["nav_membre"].delete(f"{PUBLICS}/messages/{origine}").status_code == 204
    assert [m["reponse_a"] for m in lire(client, PUBLICS, forum)] == [None]


def test_l_auteur_retire_son_message_lui_seul(s: Any, en_base: Any, client: TestClient) -> None:
    forum = publier(s, en_base)
    message = dire(s["nav_membre"], PUBLICS, forum)
    decider(s["admin"], message, "approuver")
    assert s["nav_president"].delete(f"{PUBLICS}/messages/{message}").status_code == 404
    assert s["nav_encadreur"].delete(f"{PUBLICS}/messages/{message}").status_code == 404
    # Cette route ne touche que des messages de forum.
    assert s["nav_encadreur"].delete(f"{PUBLICS}/messages/{contenu_du_forum(en_base, forum)}").status_code == 404
    assert s["nav_membre"].delete(f"{PUBLICS}/messages/{message}").status_code == 204
    assert lire(client, PUBLICS, forum) == []


@pytest.mark.parametrize("cause", ["clos", "depublie"])
def test_un_message_ne_s_approuve_pas_dans_un_forum_ferme(s: Any, en_base: Any, cause: str) -> None:
    forum = publier(s, en_base)
    message = dire(s["nav_membre"], PUBLICS, forum)
    if cause == "clos":
        s["nav_encadreur"].post(f"{MES}/{forum}/clore")
    else:
        depublier(s, contenu_du_forum(en_base, forum))
    refus = decider(s["admin"], message, "approuver")
    assert refus.status_code == 409
    assert "refuse ce message" in refus.json()["detail"]
    assert decider(s["admin"], message, "refuser", "Le forum est fermé.").status_code == 200


def test_un_message_public_signale_reste_jusqu_a_la_decision(
    s: Any, en_base: Any, client: TestClient, creer_collaborateur: Any
) -> None:
    forum = publier(s, en_base)
    message = dire(s["nav_membre"], PUBLICS, forum)
    assert signaler(s["nav_president"], PUBLICS, message).status_code == 404
    decider(s["admin"], message, "approuver")
    assert signaler(s["nav_exterieur"], PUBLICS, message).status_code == 403
    assert signaler(s["nav_membre"], PUBLICS, message).status_code == 409
    assert signaler(s["nav_encadreur"], PUBLICS, message).status_code == 204
    assert signaler(s["nav_encadreur"], PUBLICS, message).status_code == 409
    assert len(lire(client, PUBLICS, forum)) == 1
    # Un animateur ne décide pas d'un message public.
    assert retirer(s["nav_encadreur"], message).status_code == 404
    equipier = equipe(client, creer_collaborateur)
    [vu] = equipier.get(f"{ADMIN}/signalements").json()
    assert (vu["cible"], vu["cible_id"], vu["visibilite"]) == ("contenu", message, "public")
    assert equipier.post(f"{ADMIN}/messages/{message}/classer").status_code == 204
    assert equipier.post(f"{ADMIN}/messages/{message}/classer").status_code == 409
    assert equipier.get(f"{ADMIN}/signalements").json() == []
    # Retiré du site par la file de modération, il disparaît et son signalement est confirmé.
    assert signaler(s["nav_president"], PUBLICS, message).status_code == 204
    assert depublier(s, message).status_code == 200
    assert equipier.get(f"{ADMIN}/signalements").json() == []
    assert lire(client, PUBLICS, forum) == []


def test_un_animateur_exclut_de_son_forum_public(s: Any, en_base: Any) -> None:
    forum = publier(s, en_base)
    message = dire(s["nav_membre"], PUBLICS, forum)
    # En attente, le message n'est connu que de son auteur et de l'équipe.
    assert exclure(s["nav_encadreur"], forum, message).status_code == 404
    decider(s["admin"], message, "approuver")
    attente = dire(s["nav_membre"], PUBLICS, forum, "Déjà envoyé")
    assert exclure(s["nav_encadreur"], forum, message).status_code == 204
    # Ce qu'il ne pourrait plus écrire ne paraît pas non plus.
    assert decider(s["admin"], attente, "approuver").status_code == 409
    assert ecrire(s["nav_membre"], PUBLICS, forum, "Encore").status_code == 403


def test_lire_un_forum_public_n_ecrit_pas_au_journal(
    s: Any, en_base: Any, client: TestClient, creer_collaborateur: Any
) -> None:
    forum = publier(s, en_base)
    decider(s["admin"], dire(s["nav_membre"], PUBLICS, forum), "approuver")
    equipier = equipe(client, creer_collaborateur)
    assert equipier.get(f"{ADMIN}/{forum}/messages").json()["total"] == 1
    assert journal(en_base, "forum_prive_consulte") == []
    # Un public se retire par la file de modération, jamais d'ici.
    assert equipier.post(f"{ADMIN}/{forum}/retirer", json={"motif": "Pour voir"}).status_code == 409
    assert equipier.post(f"{ADMIN}/{forum}/clore", json={"motif": "Le temps d'un rappel"}).status_code == 200
    assert ecrire(s["nav_membre"], PUBLICS, forum, "Encore").status_code == 403


def test_l_equipe_ne_voit_pas_un_brouillon(s: Any, client: TestClient, creer_collaborateur: Any) -> None:
    forum = ouvrir(s["nav_encadreur"], "public")["id"]
    equipier = equipe(client, creer_collaborateur)
    assert equipier.get(ADMIN).json()["total"] == 0
    assert equipier.get(f"{ADMIN}/{forum}").status_code == 404


def test_l_equipe_filtre_les_forums(s: Any, en_base: Any, client: TestClient, creer_collaborateur: Any) -> None:
    prive, public = ouvrir(s["nav_encadreur"])["id"], publier(s, en_base)
    equipier = equipe(client, creer_collaborateur)
    vus = lambda **p: [f["id"] for f in equipier.get(ADMIN, params=p).json()["forums"]]
    assert set(vus()) == {prive, public}
    assert vus(visibilite="prive") == [prive]
    assert vus(visibilite="public") == [public]
    assert set(vus(recherche="lycée")) == {prive, public}
    assert vus(recherche="inconnu") == []


def test_retirer_son_message_clot_ses_signalements(
    s: Any, en_base: Any, client: TestClient, creer_collaborateur: Any
) -> None:
    forum = publier(s, en_base)
    message = dire(s["nav_membre"], PUBLICS, forum)
    decider(s["admin"], message, "approuver")
    signaler(s["nav_president"], PUBLICS, message)
    equipier = equipe(client, creer_collaborateur)
    assert len(equipier.get(f"{ADMIN}/signalements").json()) == 1
    assert s["nav_membre"].delete(f"{PUBLICS}/messages/{message}").status_code == 204
    assert equipier.get(f"{ADMIN}/signalements").json() == []
    assert equipier.get(ADMIN).json()["signalements_en_attente"] == 0


def test_un_message_ne_s_approuve_pas_si_le_club_est_a_l_arret(s: Any, en_base: Any) -> None:
    forum = publier(s, en_base)
    message = dire(s["nav_membre"], PUBLICS, forum)
    en_base(lambda db: db.execute(update(Club).values(etat=EtatClub.suspendu)))
    assert decider(s["admin"], message, "approuver").status_code == 409


def test_le_motif_de_l_equipe_ne_se_lit_pas_en_public(
    s: Any, en_base: Any, client: TestClient, creer_collaborateur: Any
) -> None:
    forum = publier(s, en_base)
    motif = {"motif": "Kofi M. y a donné son numéro"}
    assert equipe(client, creer_collaborateur).post(f"{ADMIN}/{forum}/clore", json=motif).status_code == 200
    for nav in (client, s["nav_membre"]):
        assert "Kofi" not in nav.get(f"{PUBLICS}/{forum}").text


def test_la_revision_en_cours_ne_se_lit_que_de_son_auteur(
    s: Any, en_base: Any, client: TestClient, creer_encadreur: Any, creer_collaborateur: Any
) -> None:
    collegue = creer_encadreur("collegue", etablissement_id=s["club"].etablissement_id)
    rattacher(en_base, collegue, s["club"])
    forum = publier(s, en_base)
    version = s["nav_encadreur"].get(f"{MES}/{forum}").json()["version"]
    s["nav_encadreur"].put(f"{MES}/{forum}", json=SUJET | {"titre": "Pas encore prêt", "version": version})
    assert s["nav_encadreur"].get(f"{MES}/{forum}").json()["titre"] == "Pas encore prêt"
    for nav, route in (
        (connecter(client, "collegue"), f"{MES}/{forum}"),
        (connecter(client, "collegue"), MES),
        (equipe(client, creer_collaborateur), f"{ADMIN}/{forum}"),
        (equipe(client, creer_collaborateur, "autre"), ADMIN),
    ):
        assert "Pas encore prêt" not in nav.get(route).text


def test_le_brouillon_d_un_collegue_ne_se_clot_pas(
    s: Any, en_base: Any, client: TestClient, creer_encadreur: Any
) -> None:
    collegue = creer_encadreur("collegue", etablissement_id=s["club"].etablissement_id)
    rattacher(en_base, collegue, s["club"])
    forum = ouvrir(s["nav_encadreur"], "public")["id"]
    assert connecter(client, "collegue").post(f"{MES}/{forum}/clore").status_code == 404
    assert s["nav_encadreur"].post(f"{MES}/{forum}/clore").status_code == 409
    assert en_base(lambda db: db.scalar(select(Forum.etat))) == "ouvert"


# Simultanéité et migration -----------------------------------------------------------------------------------------


def test_deux_envois_simultanes_ne_se_bloquent_pas(s: Any, en_base: Any) -> None:
    """Chacun répond à l'autre au même instant : les verrous se prennent dans le même ordre."""
    forum = ouvrir(s["nav_encadreur"])["id"]
    m1, m2 = dire(s["nav_membre"], CLUB, forum, "Un"), dire(s["nav_president"], CLUB, forum, "Deux")

    async def envoyer(utilisateur_id: UUID, texte: str, reponse_a: str) -> None:
        async with AsyncSession(moteur_test, expire_on_commit=False) as db:
            auteur = await db.get_one(Utilisateur, utilisateur_id)
            entree = MessageEntree(texte=texte, reponse_a=UUID(reponse_a))
            await messages_prives.envoyer(db, auteur, UUID(forum), entree)

    async def tous(_db: Any) -> None:
        await asyncio.gather(
            *(envoyer(s["membre"].id, f"a{i}", m2) for i in range(5)),
            *(envoyer(s["president"].id, f"b{i}", m1) for i in range(5)),
        )

    en_base(tous)
    assert len(lire(s["nav_membre"], CLUB, forum)) == 12


def test_des_approbations_simultanees_ne_se_bloquent_pas(s: Any, en_base: Any) -> None:
    """Chaque message répond à l'autre auteur : sans verrou souple sur les auteurs, deux modérateurs se bloqueraient."""
    forum = publier(s, en_base)
    origines = {}
    for qui in ("membre", "president"):
        origines[qui] = dire(s[f"nav_{qui}"], PUBLICS, forum, f"De {qui}")
        assert decider(s["admin"], origines[qui], "approuver").status_code == 200
    attente = [(dire(s["nav_membre"], PUBLICS, forum, f"a{i}", reponse_a=origines["president"])) for i in range(3)] + [
        dire(s["nav_president"], PUBLICS, forum, f"b{i}", reponse_a=origines["membre"]) for i in range(3)
    ]
    moderateur = en_base(lambda db: db.scalar(select(Utilisateur).where(Utilisateur.identifiant == "moderateur")))

    async def approuver(contenu_id: str) -> None:
        async with AsyncSession(moteur_test, expire_on_commit=False) as db:
            contenu = await db.get_one(Contenu, UUID(contenu_id))
            version = contenu.version
            await db.rollback()
            collaborateur = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == moderateur.id))
            assert collaborateur is not None
            acces = Acces(moderateur, collaborateur, set(MODERATION), True)  # type: ignore[arg-type]
            await decisions.approuver(db, acces, UUID(contenu_id), version, "")

    async def tous(_db: Any) -> None:
        await asyncio.gather(*(approuver(c) for c in attente))

    en_base(tous)
    assert len(lire(s["nav_membre"], PUBLICS, forum)) == 8


def test_le_retour_arriere_refuse_d_effacer_des_forums(s: Any, en_base: Any) -> None:
    ouvrir(s["nav_encadreur"])
    with pytest.raises((RuntimeError, CommandError), match="forums existent"):
        command.downgrade(configuration(), "b7d30f5ac914")
    assert en_base(lambda db: db.scalar(select(Forum.id))) is not None


def test_l_aller_retour_sans_forum(en_base: Any) -> None:
    try:
        command.downgrade(configuration(), "b7d30f5ac914")
        service = select(LigneBareme.en_service).where(LigneBareme.code == "encadreur.sujet_forum")
        assert en_base(lambda db: db.scalar(service)) is False
    finally:
        command.upgrade(configuration(), "head")
    assert en_base(lambda db: db.scalar(service)) is True
    assert en_base(lambda db: db.scalar(select(ForumMessage.id))) is None
