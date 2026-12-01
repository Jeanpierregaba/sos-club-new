"""Aides communes aux tests des forums (spec 058)."""

from collections.abc import Callable
from typing import Any

from sqlalchemy import select

from app.admin.models import JournalAudit
from app.notifications.models import Notification
from tests.conftest import Navigateur, connecter_admin
from tests.espace_club import adherer, connecter, decider, rattacher, scene

MES = "/api/mes-forums"
CLUB = "/api/clubs/moi/forums"
PUBLICS = "/api/forums"
ADMIN = "/api/admin/forums"
DROITS_FORUMS = {("tableau_de_bord", "consulter"), ("forums", "consulter"), ("forums", "modifier")}
SUJET = {
    "titre": "Comment convaincre en cantine ?",
    "axe_code": "sante-environnement",
    "presentation": "Partage ici ce qui marche dans ton lycée pour le lavage des mains.",
}


def ouvrir(navigateur: Any, visibilite: str = "prive", **autres: Any) -> dict[str, Any]:
    reponse = navigateur.post(MES, json=SUJET | {"visibilite": visibilite} | autres)
    assert reponse.status_code == 201, reponse.text
    return dict(reponse.json())


def contenu_du_forum(en_base: Callable[..., Any], forum_id: str) -> str:
    from uuid import UUID

    from app.forums.models import Forum

    return str(en_base(lambda db: db.scalar(select(Forum.contenu_id).where(Forum.id == UUID(forum_id)))))


def publier(s: dict[str, Any], en_base: Callable[..., Any], **autres: Any) -> str:
    """Un forum public de l'encadreur de la scène, approuvé ; renvoie son identifiant."""
    forum = ouvrir(s["nav_encadreur"], "public", **autres)
    soumis = s["nav_encadreur"].post(f"{MES}/{forum['id']}/soumettre", json={"version": forum["version"]})
    assert soumis.status_code == 200, soumis.text
    approuve = decider(s["admin"], contenu_du_forum(en_base, forum["id"]), "approuver")
    assert approuve.status_code == 200, approuve.text
    return str(forum["id"])


def ecrire(navigateur: Any, base: str, forum_id: str, texte: str = "Nous, on a fait une affiche.", **a: Any) -> Any:
    return navigateur.post(f"{base}/{forum_id}/messages", json={"texte": texte} | a)


def dire(navigateur: Any, base: str, forum_id: str, texte: str = "Nous, on a fait une affiche.", **a: Any) -> str:
    reponse = ecrire(navigateur, base, forum_id, texte, **a)
    assert reponse.status_code == 201, reponse.text
    return str(reponse.json()["id"])


def lire(navigateur: Any, base: str, forum_id: str) -> list[dict[str, Any]]:
    reponse = navigateur.get(f"{base}/{forum_id}/messages")
    assert reponse.status_code == 200, reponse.text
    return list(reponse.json()["messages"])


def signaler(navigateur: Any, base: str, message_id: str, motif: str = "Propos blessants") -> Any:
    return navigateur.post(f"{base}/messages/{message_id}/signalement", json={"motif": motif})


def retirer(navigateur: Any, message_id: str, etat: str = "visible", motif: str = "hors_sujet") -> Any:
    return navigateur.post(f"{MES}/messages/{message_id}/retirer", json={"motif": motif, "etat": etat})


def retirer_equipe(navigateur: Any, message_id: str, etat: str = "visible", motif: str = "Motif de l'équipe") -> Any:
    return navigateur.post(f"{ADMIN}/messages/{message_id}/retirer", json={"motif": motif, "etat": etat})


def exclure(navigateur: Any, forum_id: str, message_id: str, base: str = MES, motif: str = "regles") -> Any:
    return navigateur.post(f"{base}/{forum_id}/exclusions", json={"message_id": message_id, "motif": motif})


def equipe(
    client: Any, creer_collaborateur: Callable[..., Any], identifiant: str = "forums", **options: Any
) -> Navigateur:
    creer_collaborateur(identifiant, droits=options.pop("droits", DROITS_FORUMS), double_auth=True, **options)
    navigateur = Navigateur(client)
    connecter_admin(navigateur, identifiant)  # type: ignore[arg-type]
    return navigateur


def avis(en_base: Callable[..., Any], utilisateur_id: Any, type_: str | None = None) -> list[Notification]:
    requete = select(Notification).where(Notification.utilisateur_id == utilisateur_id)
    if type_:
        requete = requete.where(Notification.type == type_)
    return list(en_base(lambda db: db.scalars(requete)))


def journal(en_base: Callable[..., Any], action: str) -> list[JournalAudit]:
    return list(en_base(lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action == action))))


__all__ = ["adherer", "connecter", "decider", "rattacher", "scene"]
