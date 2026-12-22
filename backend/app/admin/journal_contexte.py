"""Le contexte d'une entrée du journal d'audit (spec 076), déduit à la lecture depuis sa cible.

Le journal ne garde que `cible_type`, `cible_id`, `perimetre` et `details`. La personne, le club et l'établissement
concernés se retrouvent par jointures : les entrées anciennes en profitent, le journal reste en ajout seul, et une
fusion d'établissements ou l'effacement d'un compte s'y voient d'office. Le prix : l'établissement affiché est celui
d'aujourd'hui (plan de la spec 076).

Chaque `cible_type` écrit par l'API figure dans `TYPES_AVEC_CONTEXTE` ou `TYPES_SANS_CONTEXTE` : un test le vérifie.
"""

from sqlalchemy import Select, String, Uuid, and_, case, cast, func, literal, select
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement

from app.admin.models import Collaborateur, JournalAudit
from app.agenda.models import Evenement
from app.bibliotheque.models import Ressource
from app.clubs.models import Adhesion, Club, Rattachement
from app.comptes.models import Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur
from app.forums.models import Forum, ForumMessage
from app.genie_imhotep.models import Edition, Inscription
from app.moderation.models import Contenu, VersionContenu
from app.quiz.models import Quiz
from app.referentiel.models import Dre, Etablissement, Iesg
from app.validations.models import DemandeValidation

# Les types dont la cible mène à une personne, un club, un établissement ou un libellé.
TYPES_AVEC_CONTEXTE = frozenset({
    "utilisateur", "collaborateur", "adhesion", "club", "contenu", "forum", "forum_message", "genie_inscription",
    "genie_edition", "rattachement", "etablissement", "iesg", "dre", "evenement", "quiz", "ressource",
    "demande_validation",
})  # fmt: skip
# Les types sans contexte : réglages, objets du barème ou des points, sans lien vers un établissement. L'auteur, s'il
# est élève ou encadrant, donne encore l'établissement.
TYPES_SANS_CONTEXTE = frozenset({
    "role", "semestre", "genie_rencontre", "genie_qualification", "genie_prime", "mouvement_points", "export",
    "etat_site", "carte", "annee_academique", "regles_badges", "rapport", "parametres_quiz", "certification",
    "certificat", "bareme", "annonce", "activite", "axe", "type_activite",
})  # fmt: skip

J = JournalAudit

# `cible_id` est un texte (un bloc de réglages n'est pas un UUID). Les jointures le convertissent en UUID, pour que
# chaque table soit lue par sa clé : seulement pour le type attendu, et seulement s'il est bien écrit (une entrée mal
# formée n'a pas de contexte, au lieu de faire échouer la page).


def _uuid(cible_type: str) -> ColumnElement:
    valide = and_(J.cible_type == cible_type, func.pg_input_is_valid(J.cible_id, literal("uuid")))
    return case((valide, cast(J.cible_id, Uuid)), else_=None)


def _sur(cible_type: str, colonne: ColumnElement) -> ColumnElement:
    return colonne == _uuid(cible_type)


def requete() -> Select:
    """Chaque entrée du journal et son contexte, en colonnes nommées : à filtrer après `.subquery()`."""
    auteur = aliased(Utilisateur, name="auteur")
    eleve_auteur = aliased(Eleve, name="eleve_auteur")
    encadreur_auteur = aliased(Encadreur, name="encadreur_auteur")
    collaborateur = aliased(Collaborateur, name="cible_collaborateur")
    adhesion = aliased(Adhesion, name="cible_adhesion")
    contenu = aliased(Contenu, name="cible_contenu")
    message = aliased(ForumMessage, name="cible_message")
    rattachement = aliased(Rattachement, name="cible_rattachement")
    inscription = aliased(Inscription, name="cible_inscription")
    evenement = aliased(Evenement, name="cible_evenement")
    edition = aliased(Edition, name="cible_edition")
    quiz = aliased(Quiz, name="cible_quiz")
    ressource = aliased(Ressource, name="cible_ressource")
    demande = aliased(DemandeValidation, name="cible_demande")
    forum = aliased(Forum, name="forum")
    concerne = aliased(Utilisateur, name="concerne")
    eleve_concerne = aliased(Eleve, name="eleve_concerne")
    encadreur_concerne = aliased(Encadreur, name="encadreur_concerne")
    club = aliased(Club, name="club")
    etablissement_cible = aliased(Etablissement, name="etablissement_cible")
    absorbant = aliased(Etablissement, name="etablissement_absorbant")
    etablissement = aliased(Etablissement, name="etablissement")

    concerne_id = func.coalesce(
        _uuid("utilisateur"), collaborateur.utilisateur_id, adhesion.eleve_id, contenu.auteur_id,
        rattachement.encadreur_id, message.auteur_id, demande.utilisateur_id,
    )  # fmt: skip
    forum_id = func.coalesce(_uuid("forum"), message.forum_id)
    club_id = func.coalesce(
        _uuid("club"), adhesion.club_id, contenu.club_id, forum.club_id, inscription.club_id, rattachement.club_id,
        evenement.club_id, demande.club_id,
    )  # fmt: skip
    # L'établissement du club, sinon la cible elle-même, sinon celui de la personne concernée, sinon celui de l'auteur.
    # Un établissement absorbé par une fusion (spec 042) mène à celui qui l'a absorbé.
    etablissement_brut = func.coalesce(
        club.etablissement_id, _uuid("etablissement"), eleve_concerne.etablissement_id,
        encadreur_concerne.etablissement_id, eleve_auteur.etablissement_id, encadreur_auteur.etablissement_id,
    )  # fmt: skip
    # L'établissement gardé par une fusion peut être absorbé à son tour : deux fusions de suite sont suivies.
    etablissement_id = func.coalesce(absorbant.fusionne_dans_id, absorbant.id, etablissement_cible.id)
    dre_code = func.coalesce(Iesg.dre_code, case((J.perimetre != "national", J.perimetre), else_=None))
    titre_contenu = (
        select(VersionContenu.donnees["titre"].astext)
        .where(VersionContenu.contenu_id == func.coalesce(contenu.id, forum.contenu_id))
        .order_by(VersionContenu.numero.desc())
        .limit(1)
        .scalar_subquery()
    )
    cible_libelle = case(
        (J.cible_type == "contenu", titre_contenu),
        (J.cible_type == "evenement", evenement.titre),
        # Un forum public porte son sujet dans le moteur de modération (spec 058).
        (J.cible_type.in_(["forum", "forum_message"]), func.coalesce(forum.titre, titre_contenu)),
        (J.cible_type == "club", club.nom),
        (J.cible_type == "etablissement", etablissement_cible.nom),
        (J.cible_type == "iesg", Iesg.nom),
        (J.cible_type == "dre", Dre.nom),
        (J.cible_type == "quiz", quiz.titre),
        (J.cible_type == "ressource", ressource.titre),
        (J.cible_type == "genie_edition", func.concat(cast(edition.numero, String), literal("e édition"))),
        else_=None,
    )

    return (
        select(
            J,
            auteur.role.label("auteur_profil"),
            eleve_auteur.pseudonyme.label("auteur_pseudonyme"),
            concerne_id.label("concerne_id"),
            concerne.role.label("concerne_profil"),
            concerne.prenom.label("concerne_prenom"),
            concerne.nom.label("concerne_nom"),
            concerne.identifiant.label("concerne_identifiant"),
            concerne.statut.label("concerne_statut"),
            eleve_concerne.pseudonyme.label("concerne_pseudonyme"),
            club.id.label("club_id"),
            club.nom.label("club_nom"),
            etablissement.id.label("etablissement_id"),
            etablissement.nom.label("etablissement_nom"),
            Iesg.id.label("iesg_id"),
            Iesg.nom.label("iesg_nom"),
            dre_code.label("dre_code"),
            Dre.nom.label("dre_nom"),
            cible_libelle.label("cible_libelle"),
        )
        .select_from(J)
        .outerjoin(auteur, auteur.id == J.auteur_id)
        .outerjoin(eleve_auteur, eleve_auteur.utilisateur_id == auteur.id)
        .outerjoin(encadreur_auteur, encadreur_auteur.utilisateur_id == auteur.id)
        .outerjoin(collaborateur, _sur("collaborateur", collaborateur.id))
        .outerjoin(adhesion, _sur("adhesion", adhesion.id))
        .outerjoin(contenu, _sur("contenu", contenu.id))
        .outerjoin(message, _sur("forum_message", message.id))
        .outerjoin(rattachement, _sur("rattachement", rattachement.id))
        .outerjoin(inscription, _sur("genie_inscription", inscription.id))
        .outerjoin(evenement, _sur("evenement", evenement.id))
        .outerjoin(edition, _sur("genie_edition", edition.id))
        .outerjoin(quiz, _sur("quiz", quiz.id))
        .outerjoin(ressource, _sur("ressource", ressource.id))
        .outerjoin(demande, _sur("demande_validation", demande.id))
        .outerjoin(forum, forum.id == forum_id)
        .outerjoin(concerne, concerne.id == concerne_id)
        .outerjoin(eleve_concerne, eleve_concerne.utilisateur_id == concerne.id)
        .outerjoin(encadreur_concerne, encadreur_concerne.utilisateur_id == concerne.id)
        .outerjoin(club, club.id == club_id)
        .outerjoin(etablissement_cible, etablissement_cible.id == etablissement_brut)
        .outerjoin(absorbant, absorbant.id == etablissement_cible.fusionne_dans_id)
        .outerjoin(etablissement, etablissement.id == etablissement_id)
        .outerjoin(Iesg, Iesg.id == func.coalesce(etablissement.iesg_id, _uuid("iesg")))
        .outerjoin(Dre, Dre.code == dre_code)
    )
