"""Messages, signalements et exclusions des forums privés (spec 058)."""

import asyncio
import contextlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4, uuid7

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.comptes.inscription import Refus
from app.comptes.models import StatutCompte, Utilisateur
from app.forums import animation
from app.forums.models import EtatMessage, Forum, ForumMessage, ForumSignalement
from app.forums.schemas import LIBELLES_MOTIFS, MotifAnimation, RetraitEntree
from tests.conftest import moteur_test
from tests.forums import (
    ADMIN,
    CLUB,
    MES,
    SUJET,
    adherer,
    avis,
    connecter,
    dire,
    ecrire,
    equipe,
    exclure,
    journal,
    lire,
    ouvrir,
    rattacher,
    retirer,
    retirer_equipe,
    scene,
    signaler,
)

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
    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.id == s["encadreur"].id).values(nom="Agbeko", prenom="Kossi")
        )
    )
    collegue = creer_encadreur("collegue", etablissement_id=s["club"].etablissement_id)
    rattacher(en_base, collegue, s["club"])
    s["collegue"] = collegue
    s["nav_collegue"] = connecter(client, "collegue")
    s["equipe"] = equipe(client, creer_collaborateur)
    s["forum"] = ouvrir(s["nav_encadreur"])["id"]
    return s


def test_un_message_parait_aussitot_avec_sa_seule_signature(s: Any) -> None:
    dire(s["nav_membre"], CLUB, s["forum"], "Bonjour à <b>tous</b>")
    dire(s["nav_encadreur"], CLUB, s["forum"], "Bienvenue !")
    [message, reponse] = lire(s["nav_president"], CLUB, s["forum"])
    assert message["texte"] == "Bonjour à <b>tous</b>"
    assert message["signature"] == {"profil": "eleve", "nom": "Ama du Golfe", "fonction": None, "club": None}
    assert (message["animateur"], message["mien"]) == (False, False)
    assert reponse["signature"]["nom"] == "Kossi A."
    assert reponse["animateur"] is True


def test_aucune_reponse_ne_porte_le_nom_d_un_eleve(s: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"])
    signaler(s["nav_president"], CLUB, message)
    assert exclure(s["nav_encadreur"], s["forum"], message).status_code == 204
    for nav, route in (
        (s["nav_president"], f"{CLUB}/{s['forum']}/messages"),
        (s["nav_president"], CLUB),
        (s["nav_encadreur"], f"{MES}/{s['forum']}/animation"),
        (s["nav_encadreur"], MES),
        (s["nav_encadreur"], f"{CLUB}/{s['forum']}/messages"),
        (s["equipe"], f"{ADMIN}/{s['forum']}/messages"),
        (s["equipe"], f"{ADMIN}/signalements"),
    ):
        texte = nav.get(route).text
        assert "secret" not in texte, route
        # Le compte d'un élève n'est connu que de l'équipe.
        assert (str(s["membre"].id) in texte) == route.endswith("/messages") * (nav is s["equipe"]), route


def test_un_message_vide_ou_trop_long_est_refuse(s: Any) -> None:
    for texte in ("", "   ", "a" * 1001):
        assert ecrire(s["nav_membre"], CLUB, s["forum"], texte).status_code == 422
    dire(s["nav_membre"], CLUB, s["forum"], "é" * 1000)


def test_un_double_envoi_ne_fait_qu_un_message(s: Any) -> None:
    premier = ecrire(s["nav_membre"], CLUB, s["forum"], "Salut")
    second = ecrire(s["nav_membre"], CLUB, s["forum"], "Salut")
    assert (premier.status_code, second.status_code) == (201, 200)
    assert premier.json()["id"] == second.json()["id"]
    assert len(lire(s["nav_membre"], CLUB, s["forum"])) == 1


def test_au_plus_cent_messages_par_jour(s: Any, en_base: Any) -> None:
    async def remplir(db: Any) -> None:
        for i in range(100):
            db.add(
                ForumMessage(
                    id=uuid7(), forum_id=UUID(s["forum"]), auteur_id=s["membre"].id, texte=f"n{i}", etat="visible",
                    cree_le=datetime.now(UTC),
                )
            )  # fmt: skip

    en_base(remplir)
    assert ecrire(s["nav_membre"], CLUB, s["forum"], "Un de trop").status_code == 429
    dire(s["nav_president"], CLUB, s["forum"], "Moi je peux")


def test_une_reponse_previent_l_auteur_sur_un_seul_niveau(s: Any, en_base: Any) -> None:
    origine = dire(s["nav_membre"], CLUB, s["forum"])
    reponse = dire(s["nav_president"], CLUB, s["forum"], "Bonne idée", reponse_a=origine)
    suite = dire(s["nav_encadreur"], CLUB, s["forum"], "Oui, bravo", reponse_a=reponse)
    messages = {m["id"]: m for m in lire(s["nav_membre"], CLUB, s["forum"])}
    assert messages[reponse]["reponse_a"] == origine
    assert messages[suite]["reponse_a"] == origine
    [notification] = avis(en_base, s["membre"].id, "forum_reponse")
    assert notification.lien == f"/mon-club/forums/{s['forum']}"
    assert len(avis(en_base, s["president"].id, "forum_reponse")) == 1
    # Se répondre à soi-même ne prévient personne.
    dire(s["nav_membre"], CLUB, s["forum"], "Je précise", reponse_a=origine)
    assert len(avis(en_base, s["membre"].id, "forum_reponse")) == 1


def test_on_ne_repond_pas_a_un_message_absent_ou_d_un_autre_forum(s: Any) -> None:
    autre = ouvrir(s["nav_encadreur"], titre="Un second forum")["id"]
    ailleurs = dire(s["nav_membre"], CLUB, autre)
    assert ecrire(s["nav_membre"], CLUB, s["forum"], "Oui", reponse_a=ailleurs).status_code == 409
    assert ecrire(s["nav_membre"], CLUB, s["forum"], "Oui", reponse_a=str(uuid4())).status_code == 409


def test_l_auteur_retire_son_message_lui_seul(s: Any, en_base: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"])
    assert s["nav_president"].delete(f"{CLUB}/messages/{message}").status_code == 404
    assert s["nav_membre"].delete(f"{CLUB}/messages/{message}").status_code == 204
    assert s["nav_membre"].delete(f"{CLUB}/messages/{message}").status_code == 409
    [vu] = lire(s["nav_president"], CLUB, s["forum"])
    assert (vu["etat"], vu["texte"], vu["signature"]) == ("retire", None, None)
    assert vu["retire_par_auteur"] is True
    assert ecrire(s["nav_president"], CLUB, s["forum"], "Oui", reponse_a=message).status_code == 409


def test_l_ouverture_previent_le_club_et_lui_seul(s: Any, en_base: Any) -> None:
    for cible in ("membre", "president", "collegue"):
        [notification] = avis(en_base, s[cible].id, "forum_ouvert")
        assert notification.lien == f"/mon-club/forums/{s['forum']}"
    assert avis(en_base, s["exterieur"].id) == []
    assert avis(en_base, s["encadreur"].id, "forum_ouvert") == []


def test_le_compte_supprime_laisse_son_message_anonyme(s: Any, en_base: Any) -> None:
    dire(s["nav_membre"], CLUB, s["forum"])
    en_base(lambda db: db.execute(update(ForumMessage).values(auteur_id=None)))
    [vu] = lire(s["nav_president"], CLUB, s["forum"])
    assert vu["signature"]["nom"] == "Compte fermé"


# Signalements ------------------------------------------------------------------------------------------------------


def test_un_message_signale_est_masque_puis_retabli_une_fois(s: Any, en_base: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"], "Un message discuté")
    assert signaler(s["nav_president"], CLUB, message).status_code == 204
    for nav in (s["nav_membre"], s["nav_president"], s["nav_collegue"]):
        [vu] = lire(nav, CLUB, s["forum"])
        assert (vu["etat"], vu["texte"], vu["signature"]) == ("masque", None, None)
    # Masqué : son auteur ne l'efface pas avant la décision, et personne n'y répond.
    assert s["nav_membre"].delete(f"{CLUB}/messages/{message}").status_code == 409
    assert ecrire(s["nav_president"], CLUB, s["forum"], "Oui", reponse_a=message).status_code == 409
    assert len(avis(en_base, s["encadreur"].id, "forum_signalement")) == 1

    [signale] = s["nav_encadreur"].get(f"{MES}/{s['forum']}/animation").json()["signalements"]
    assert (signale["texte"], signale["nombre"], signale["decidable"]) == ("Un message discuté", 1, True)
    assert signale["motifs"] == ["Propos blessants"]
    assert s["nav_encadreur"].get(f"{MES}/{s['forum']}").json()["signalements"] == 1
    assert s["nav_encadreur"].post(f"{MES}/messages/{message}/retablir").status_code == 204
    assert s["nav_collegue"].post(f"{MES}/messages/{message}/retablir").status_code == 409
    assert lire(s["nav_president"], CLUB, s["forum"])[0]["texte"] == "Un message discuté"

    # Rétabli, il n'est plus masqué : signaler ne fait taire personne. Le nouveau signalement se traite quand même.
    assert signaler(s["nav_president"], CLUB, message).status_code == 409
    assert signaler(s["nav_collegue"], CLUB, message).status_code == 204
    assert lire(s["nav_president"], CLUB, s["forum"])[0]["etat"] == "visible"
    assert len(s["nav_encadreur"].get(f"{MES}/{s['forum']}/animation").json()["signalements"]) == 1
    assert s["nav_encadreur"].post(f"{MES}/messages/{message}/retablir").status_code == 204
    assert s["nav_encadreur"].get(f"{MES}/{s['forum']}/animation").json()["signalements"] == []
    assert len(journal(en_base, "forum_message_retabli")) == 2


def test_un_message_signale_se_retire_avec_un_motif(s: Any, en_base: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"])
    signaler(s["nav_president"], CLUB, message)
    libelle = LIBELLES_MOTIFS[MotifAnimation.propos_blessants]
    # L'état lu : sans lui, une décision pourrait en écraser une autre.
    assert retirer(s["nav_encadreur"], message, "visible", "propos_blessants").status_code == 409
    assert retirer(s["nav_encadreur"], message, "masque", "propos_blessants").status_code == 204
    assert retirer(s["nav_collegue"], message, "masque").status_code == 409
    assert s["nav_collegue"].post(f"{MES}/messages/{message}/retablir").status_code == 409
    assert lire(s["nav_membre"], CLUB, s["forum"])[0]["motif"] == libelle
    assert lire(s["nav_president"], CLUB, s["forum"])[0]["motif"] is None
    [notification] = avis(en_base, s["membre"].id, "forum_message_retire")
    assert notification.message == libelle
    [ligne] = journal(en_base, "forum_message_retire")
    assert "affiche" not in str(ligne.details)
    assert "motif" not in ligne.details
    etat = en_base(lambda db: db.scalar(select(ForumSignalement.etat)))
    assert etat == "confirme"


def test_un_encadreur_retire_un_message_sans_attendre_un_signalement(s: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"])
    assert retirer(s["nav_encadreur"], message).status_code == 204


@pytest.mark.parametrize("decideur", ["nav_encadreur", "nav_collegue"])
def test_le_message_d_un_encadreur_ne_se_decide_que_par_l_equipe(s: Any, decideur: str, en_base: Any) -> None:
    message = dire(s["nav_encadreur"], CLUB, s["forum"], "Un mot d'encadrant")
    assert signaler(s["nav_membre"], CLUB, message).status_code == 204
    # Masqué comme un autre ; les encadreurs du club ne sont pas juges de leur collègue.
    assert lire(s["nav_membre"], CLUB, s["forum"])[0]["etat"] == "masque"
    assert avis(en_base, s["collegue"].id, "forum_signalement") == []
    [signale] = s[decideur].get(f"{MES}/{s['forum']}/animation").json()["signalements"]
    assert signale["decidable"] is False
    assert s[decideur].post(f"{MES}/messages/{message}/retablir").status_code == 403
    assert retirer(s[decideur], message, "masque").status_code == 403
    assert exclure(s[decideur], s["forum"], message).status_code == 403
    [vu] = s["equipe"].get(f"{ADMIN}/signalements").json()
    assert (vu["cible_id"], vu["role"], vu["visibilite"]) == (message, "encadreur", "prive")
    assert s["equipe"].post(f"{ADMIN}/messages/{message}/classer").status_code == 204
    assert lire(s["nav_membre"], CLUB, s["forum"])[0]["etat"] == "visible"


def test_on_ne_signale_ni_son_message_ni_deux_fois(s: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"])
    assert signaler(s["nav_membre"], CLUB, message).status_code == 409
    assert signaler(s["nav_president"], CLUB, message).status_code == 204
    assert signaler(s["nav_president"], CLUB, message).status_code == 409
    assert signaler(s["nav_president"], CLUB, str(uuid4())).status_code == 404


def test_au_plus_dix_signalements_par_jour(s: Any) -> None:
    messages = [dire(s["nav_membre"], CLUB, s["forum"], f"Message {i}") for i in range(11)]
    for message in messages[:10]:
        assert signaler(s["nav_president"], CLUB, message).status_code == 204
    assert signaler(s["nav_president"], CLUB, messages[10]).status_code == 429


def test_on_signale_encore_dans_un_forum_clos(s: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"])
    s["nav_encadreur"].post(f"{MES}/{s['forum']}/clore")
    assert signaler(s["nav_president"], CLUB, message).status_code == 204


def test_un_retrait_ne_passe_pas_apres_un_retablissement(s: Any) -> None:
    """Deux animateurs ont le même signalement sous les yeux : la première décision l'emporte."""
    message = dire(s["nav_membre"], CLUB, s["forum"])
    signaler(s["nav_president"], CLUB, message)
    assert s["nav_encadreur"].post(f"{MES}/messages/{message}/retablir").status_code == 204
    assert retirer(s["nav_collegue"], message, "masque").status_code == 409
    assert retirer_equipe(s["equipe"], message, "masque").status_code == 409
    assert lire(s["nav_membre"], CLUB, s["forum"])[0]["etat"] == "visible"


def test_l_auteur_est_prevenu_du_retablissement(s: Any, en_base: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"])
    signaler(s["nav_president"], CLUB, message)
    s["nav_encadreur"].post(f"{MES}/messages/{message}/retablir")
    assert len(avis(en_base, s["membre"].id, "forum_message_retabli")) == 1
    # Signalé de nouveau, il reste visible, mais son auteur attend la décision pour le retirer.
    signaler(s["nav_collegue"], CLUB, message)
    assert s["nav_membre"].delete(f"{CLUB}/messages/{message}").status_code == 409


def test_aucun_texte_libre_ne_va_d_un_encadreur_a_un_eleve(s: Any) -> None:
    """Un motif libre, lu du seul élève, serait un message individuel d'adulte à mineur (ADR-0017)."""
    message = dire(s["nav_membre"], CLUB, s["forum"])
    libre = "Appelle-moi ce soir"
    assert retirer(s["nav_encadreur"], message, motif=libre).status_code == 422
    assert exclure(s["nav_encadreur"], s["forum"], message, motif=libre).status_code == 422
    # Le motif d'un signalement, lu des encadreurs, passe par le même filtre qu'un message.
    refus = signaler(s["nav_president"], CLUB, message, "Écris-moi au 90 12 34 56")
    assert refus.status_code == 422
    assert "numéro" in refus.json()["detail"]
    assert lire(s["nav_membre"], CLUB, s["forum"])[0]["etat"] == "visible"


def test_le_sujet_d_un_forum_passe_par_le_filtre(s: Any) -> None:
    corps = SUJET | {"visibilite": "prive", "titre": "Appelle au 90 12 34 56"}
    assert s["nav_encadreur"].post(MES, json=corps).status_code == 422
    forum = s["nav_encadreur"].get(f"{MES}/{s['forum']}").json()
    corps = SUJET | {"version": forum["version"], "presentation": "Écris-moi à ama@exemple.com pour venir."}
    assert s["nav_encadreur"].put(f"{MES}/{s['forum']}", json=corps).status_code == 422


def test_le_message_d_un_compte_supprime_se_decide_par_l_equipe(s: Any, en_base: Any) -> None:
    """Il a pu être celui d'un encadrant."""
    message = dire(s["nav_membre"], CLUB, s["forum"])
    en_base(lambda db: db.execute(update(ForumMessage).values(auteur_id=None)))
    assert retirer(s["nav_encadreur"], message).status_code == 403
    assert retirer_equipe(s["equipe"], message).status_code == 204


@pytest.mark.parametrize("qui", ["membre", "collegue"])
def test_un_compte_suspendu_perd_sa_signature(s: Any, en_base: Any, qui: str) -> None:
    dire(s[f"nav_{qui}"], CLUB, s["forum"])
    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.id == s[qui].id).values(statut=StatutCompte.suspendu)
        )
    )
    [vu] = lire(s["nav_president"], CLUB, s["forum"])
    assert (vu["signature"]["nom"], vu["animateur"]) == ("Compte fermé", False)


def test_la_meme_reponse_a_deux_messages_n_est_pas_un_doublon(s: Any) -> None:
    m1, m2 = dire(s["nav_membre"], CLUB, s["forum"], "Un"), dire(s["nav_membre"], CLUB, s["forum"], "Deux")
    dire(s["nav_president"], CLUB, s["forum"], "Merci !", reponse_a=m1)
    dire(s["nav_president"], CLUB, s["forum"], "Merci !", reponse_a=m2)
    assert ecrire(s["nav_president"], CLUB, s["forum"], "Merci !", reponse_a=m2).status_code == 200


def test_les_decisions_simultanees_ne_s_ecrasent_pas(s: Any, en_base: Any) -> None:
    message = UUID(dire(s["nav_membre"], CLUB, s["forum"]))
    signaler(s["nav_president"], CLUB, str(message))
    resultats: list[str] = []

    async def decider_(utilisateur_id: UUID, retirer_: bool) -> None:
        async with AsyncSession(moteur_test, expire_on_commit=False) as db:
            par = await db.get_one(Utilisateur, utilisateur_id)
            try:
                if retirer_:
                    entree = RetraitEntree(motif=MotifAnimation.regles, etat=EtatMessage.masque)
                    await animation.retirer(db, par, message, entree, "")
                else:
                    await animation.retablir(db, par, message, "")
                resultats.append("ok")
            except Refus as refus:
                resultats.append(str(refus.statut))

    async def tous(_db: Any) -> None:
        await asyncio.gather(
            *(decider_(s[qui].id, retirer_) for qui in ("encadreur", "collegue") for retirer_ in (True, False))
        )

    en_base(tous)
    assert sorted(resultats) == ["409", "409", "409", "ok"]


def test_le_plafond_des_signalements_tient_sous_concurrence(s: Any, en_base: Any) -> None:
    messages = [UUID(dire(s["nav_membre"], CLUB, s["forum"], f"Message {i}")) for i in range(14)]

    async def signaler_(message: UUID) -> None:
        async with AsyncSession(moteur_test, expire_on_commit=False) as db:
            par = await db.get_one(Utilisateur, s["president"].id)
            with contextlib.suppress(Refus):
                await animation.signaler_prive(db, par, message, "Propos blessants")

    async def tous(_db: Any) -> None:
        await asyncio.gather(*(signaler_(m) for m in messages))

    en_base(tous)
    assert en_base(lambda db: db.scalar(select(func.count()).select_from(ForumSignalement))) == 10


# Exclusions --------------------------------------------------------------------------------------------------------


def test_un_eleve_exclu_lit_mais_n_ecrit_ni_ne_signale(s: Any, en_base: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"])
    autre = dire(s["nav_president"], CLUB, s["forum"], "Un autre message")
    assert exclure(s["nav_encadreur"], s["forum"], message).status_code == 204
    assert exclure(s["nav_encadreur"], s["forum"], message).status_code == 409
    assert len(lire(s["nav_membre"], CLUB, s["forum"])) == 2
    assert ecrire(s["nav_membre"], CLUB, s["forum"], "Encore").status_code == 403
    assert signaler(s["nav_membre"], CLUB, autre).status_code == 403
    # Il garde les autres forums de son club.
    dire(s["nav_membre"], CLUB, ouvrir(s["nav_encadreur"], titre="Un second forum")["id"])
    [exclu] = s["nav_collegue"].get(f"{MES}/{s['forum']}/animation").json()["exclusions"]
    assert (exclu["pseudonyme"], exclu["motif"]) == ("Ama du Golfe", LIBELLES_MOTIFS[MotifAnimation.regles])
    assert s["nav_collegue"].delete(f"{MES}/{s['forum']}/exclusions/{exclu['id']}").status_code == 204
    assert s["nav_collegue"].delete(f"{MES}/{s['forum']}/exclusions/{exclu['id']}").status_code == 404
    dire(s["nav_membre"], CLUB, s["forum"], "Merci")
    assert len(avis(en_base, s["membre"].id, "forum_exclusion")) == 2


def test_on_n_exclut_que_l_auteur_d_un_message_du_forum(s: Any) -> None:
    autre = ouvrir(s["nav_encadreur"], titre="Un second forum")["id"]
    ailleurs = dire(s["nav_membre"], CLUB, autre)
    assert exclure(s["nav_encadreur"], s["forum"], ailleurs).status_code == 404


# Équipe ------------------------------------------------------------------------------------------------------------


def test_lire_un_forum_prive_s_inscrit_au_journal_sans_le_texte(s: Any, en_base: Any) -> None:
    dire(s["nav_membre"], CLUB, s["forum"], "Texte très personnel")
    lu = s["equipe"].get(f"{ADMIN}/{s['forum']}/messages")
    [message] = lu.json()["messages"]
    assert (message["texte"], message["auteur"], message["utilisateur_id"]) == (
        "Texte très personnel", "Ama du Golfe", str(s["membre"].id),
    )  # fmt: skip
    assert lu.headers["cache-control"] == "no-store"
    [ligne] = journal(en_base, "forum_prive_consulte")
    assert ligne.cible_id == s["forum"]
    assert "personnel" not in str(ligne.details)
    # Ouvrir la fiche du forum compte aussi, une fois par quart d'heure ; chaque page de messages, toujours.
    for _ in range(2):
        s["equipe"].get(f"{ADMIN}/{s['forum']}")
        s["equipe"].get(f"{ADMIN}/{s['forum']}/messages")
    vues = [ligne.details["vue"] for ligne in journal(en_base, "forum_prive_consulte")]
    assert sorted(vues) == ["forum", "messages", "messages", "messages"]


def test_lire_les_signalements_prives_s_inscrit_au_journal(s: Any, en_base: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"], "Texte très personnel")
    signaler(s["nav_president"], CLUB, message)
    s["equipe"].get(f"{ADMIN}/signalements")
    [ligne] = journal(en_base, "forum_prive_consulte")
    assert "personnel" not in str(ligne.details)


def test_l_equipe_retire_un_message_et_exclut(s: Any, en_base: Any) -> None:
    message = dire(s["nav_membre"], CLUB, s["forum"])
    # L'équipe remplace l'exclusion d'un encadreur, qui pourrait sinon la lever.
    assert exclure(s["nav_encadreur"], s["forum"], message).status_code == 204
    assert exclure(s["equipe"], s["forum"], message, ADMIN, "Décision de l'équipe").status_code == 204
    assert exclure(s["equipe"], s["forum"], message, ADMIN, "Décision de l'équipe").status_code == 409
    assert retirer_equipe(s["equipe"], message).status_code == 204
    assert retirer_equipe(s["equipe"], message).status_code == 409
    assert s["equipe"].post(f"{ADMIN}/messages/{message}/classer").status_code == 409
    # Un encadreur ne revient pas sur une exclusion de l'équipe.
    [exclu] = s["nav_encadreur"].get(f"{MES}/{s['forum']}/animation").json()["exclusions"]
    assert s["nav_encadreur"].delete(f"{MES}/{s['forum']}/exclusions/{exclu['id']}").status_code == 403
    assert ecrire(s["nav_membre"], CLUB, s["forum"], "Encore").status_code == 403
    assert exclu["par_equipe"] is True
    [vu] = s["equipe"].get(f"{ADMIN}/{s['forum']}").json()["exclusions"]
    assert vu["id"] == exclu["id"]
    assert s["equipe"].delete(f"{ADMIN}/{s['forum']}/exclusions/{exclu['id']}").status_code == 204
    assert s["equipe"].delete(f"{ADMIN}/{s['forum']}/exclusions/{exclu['id']}").status_code == 404
    dire(s["nav_membre"], CLUB, s["forum"], "Encore")


def test_un_forum_clos_par_l_equipe_n_est_rouvert_que_par_elle(s: Any, en_base: Any) -> None:
    dire(s["nav_membre"], CLUB, s["forum"])
    assert s["equipe"].post(f"{ADMIN}/{s['forum']}/clore", json={"motif": ""}).status_code == 422
    clos = s["equipe"].post(f"{ADMIN}/{s['forum']}/clore", json={"motif": "Le temps d'un rappel"})
    assert (clos.json()["etat"], clos.json()["motif"]) == ("clos", "Le temps d'un rappel")
    assert s["nav_encadreur"].post(f"{MES}/{s['forum']}/rouvrir").status_code == 403
    version = s["nav_encadreur"].get(f"{MES}/{s['forum']}").json()["version"]
    assert s["nav_encadreur"].put(f"{MES}/{s['forum']}", json=SUJET | {"version": version}).status_code == 403
    # Le motif de l'équipe se lit des encadreurs, pas des élèves : il peut nommer quelqu'un.
    assert s["nav_encadreur"].get(f"{MES}/{s['forum']}").json()["motif_decision"] == "Le temps d'un rappel"
    assert "rappel" not in s["nav_membre"].get(f"{CLUB}/{s['forum']}").text
    assert ecrire(s["nav_membre"], CLUB, s["forum"], "Encore").status_code == 403
    assert s["equipe"].post(f"{ADMIN}/{s['forum']}/rouvrir").json()["etat"] == "ouvert"
    dire(s["nav_membre"], CLUB, s["forum"], "Encore")
    assert [n.message for n in avis(en_base, s["encadreur"].id, "forum_equipe")] == ["Le temps d'un rappel", None]


def test_l_equipe_fige_un_forum_deja_clos_par_un_encadreur(s: Any) -> None:
    s["nav_encadreur"].post(f"{MES}/{s['forum']}/clore")
    motif = {"motif": "Le temps d'un rappel"}
    assert s["equipe"].post(f"{ADMIN}/{s['forum']}/clore", json=motif).status_code == 200
    assert s["equipe"].post(f"{ADMIN}/{s['forum']}/clore", json=motif).status_code == 409
    assert s["nav_encadreur"].post(f"{MES}/{s['forum']}/rouvrir").status_code == 403


def test_un_forum_retire_disparait_pour_le_club(s: Any) -> None:
    dire(s["nav_membre"], CLUB, s["forum"])
    assert s["equipe"].post(f"{ADMIN}/{s['forum']}/retirer", json={"motif": "Contraire à la charte"}).status_code == 200
    for nav in (s["nav_membre"], s["nav_encadreur"]):
        assert nav.get(f"{CLUB}/{s['forum']}").status_code == 404
        assert nav.get(CLUB).json()["total"] == 0
    assert s["nav_encadreur"].get(MES).json()["forums"] == []
    # L'équipe le lit encore, et peut le rouvrir.
    assert s["equipe"].get(f"{ADMIN}/{s['forum']}/messages").json()["total"] == 1
    assert s["equipe"].post(f"{ADMIN}/{s['forum']}/rouvrir").status_code == 200
    assert s["nav_membre"].get(f"{CLUB}/{s['forum']}").status_code == 200


def test_la_fiche_d_un_forum_ne_bouge_pas_quand_on_y_ecrit(s: Any, en_base: Any) -> None:
    """La version protège le sujet : un message ne la change pas."""
    avant = s["nav_encadreur"].get(f"{MES}/{s['forum']}").json()["version"]
    dire(s["nav_membre"], CLUB, s["forum"])
    assert s["nav_encadreur"].get(f"{MES}/{s['forum']}").json()["version"] == avant
    forum = en_base(lambda db: db.get(Forum, UUID(s["forum"])))
    assert forum.dernier_message_le is not None


def test_un_nouveau_membre_lit_tout_le_fil(s: Any, creer_eleve: Any, en_base: Any, client: TestClient) -> None:
    dire(s["nav_membre"], CLUB, s["forum"])
    nouveau = creer_eleve("nouveau", "Edem arrive", etablissement_id=s["club"].etablissement_id)
    adherer(en_base, nouveau, s["club"])
    assert len(lire(connecter(client, "nouveau"), CLUB, s["forum"])) == 1
