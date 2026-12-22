"""Catalogue des droits de l'espace administrateur (spec 015, ADR-0008).

Un droit est un couple (module, action). Un module n'entre au catalogue que lorsqu'une route le sert : rien n'y est
annoncé d'avance. La gestion des collaborateurs et des rôles n'y figure pas : elle est réservée au
super-administrateur et ne se délègue pas (`RESERVES`, affichés seulement).
"""

from enum import StrEnum


class Action(StrEnum):
    consulter = "consulter"
    creer = "creer"
    modifier = "modifier"
    soumettre = "soumettre"
    approuver = "approuver"
    depublier = "depublier"
    exporter = "exporter"


LIBELLES_ACTIONS: dict[Action, str] = {
    Action.consulter: "Consulter",
    Action.creer: "Créer",
    Action.modifier: "Modifier",
    Action.soumettre: "Soumettre",
    Action.approuver: "Approuver",
    Action.depublier: "Dépublier",
    Action.exporter: "Exporter",
}

C, CR, M, S, A, D, E = (
    Action.consulter,
    Action.creer,
    Action.modifier,
    Action.soumettre,
    Action.approuver,
    Action.depublier,
    Action.exporter,
)

# identifiant : (libellé, actions possibles)
MODULES: dict[str, tuple[str, tuple[Action, ...]]] = {
    "tableau_de_bord": ("Tableau de bord", (C,)),
    "inscrits": ("Inscrits", (C, M, E)),
    "statistiques": ("Statistiques", (C, E)),
    # Fiche d'adhésion de l'élève (spec 030) : données personnelles d'un mineur, lecture seule et journalisée.
    "fiches_eleves": ("Fiches d'adhésion des élèves", (C,)),
    "journal": ("Journal d'audit", (C,)),
    # File de modération (spec 023) : un collaborateur de DRE ne voit que les contenus des auteurs de sa DRE.
    "moderation": ("Modération", (C, A, D)),
    # La file des clubs et des passations arrive avec la spec 019 ; le droit `clubs` existait déjà.
    "clubs": ("Clubs et DRE", (C, CR, M, A)),
    # Articles de l'équipe nationale (spec 061) : niveau national seulement.
    "contenus": ("Articles de l'équipe", (C, CR, M, S, A, D)),
    # Agenda (spec 041) : événements nationaux et régionaux, décisions sur ceux des clubs. Les campagnes viendront avec R21.
    "agenda": ("Agenda et campagnes", (C, CR, M, S, A, D)),
    # Archive des rapports (spec 038) : les décisions passent par la modération ; ici, lire et exporter.
    "rapports": ("Rapports d'activités", (C, E)),
    "quiz": ("Quiz et certification", (C, CR, M, S, A, D)),
    # Bibliothèque (spec 028) : depuis la spec 073, « Approuver » publie un brouillon aussitôt, sans file.
    "bibliotheque": ("Bibliothèque", (C, CR, M, A, D)),
    # Lire seulement : toute écriture de points est réservée au super-administrateur (spec 079).
    "points": ("Points et classements", (C,)),
    # Vérification des encadreurs (spec 018) : un collaborateur de DRE ne voit que les demandes de sa DRE.
    "encadreurs": ("Encadrants à vérifier", (C, A)),
    # Partages d'articles (specs 044 et 078) : les retirer exige aussi la modération, dans son périmètre.
    # La file elle-même se lit avec « modération : consulter » : ce module ne porte que la décision.
    "partages": ("Partages d'articles", (A,)),
    # Forums (spec 058) : lire les forums, privés compris, et modérer les privés. Les forums publics et leurs messages
    # se décident avec « modération ».
    "forums": ("Forums", (C, M)),
    # Spec 060 : suspendre ou réactiver une carte, au niveau national.
    "cartes": ("Cartes et QR codes", (M,)),
    # Spec 060 : trois zones longtemps réservées au super-administrateur, désormais délégables.
    "activite": ("Suivi d'activité", (C, E)),
    "maintenance": ("Maintenance et annonce", (C, M)),
    # Les DRE, IESG, axes et types d'activité. Les lire et gérer les établissements restent dans « clubs ».
    "referentiel": ("Référentiel national", (CR, M)),
    # Championnat Génie Imhotep (spec 068) : éditions, inscriptions des clubs, rencontres et primés. Un collaborateur de
    # DRE ne voit que les clubs de sa DRE et ne saisit que les 4 premières phases.
    "genie_imhotep": ("Championnat Génie Imhotep", (C, CR, M, A, E)),
    # Annonces en popup (spec 069) : publiées sans relecture, sur tout le site, pendant leur période.
    "annonces": ("Annonces", (C, CR, M)),
    # Spec 079 : une suppression de compte, un retrait d'affiliation ou un changement d'établissement n'a d'effet
    # qu'une fois validé. Un collaborateur de DRE ne voit et ne décide que les demandes de sa DRE.
    "suppressions": ("Suppressions de compte", (C, A)),
    "retraits": ("Retraits et changements d'établissement", (C, A)),
}

# Droits qui exigent la double authentification (CDC admin, 12A.1).
SENSIBLES: frozenset[tuple[str, Action]] = frozenset(
    {
        # La file montre le nom complet et l'établissement de l'auteur.
        ("moderation", C),
        ("moderation", A),
        ("moderation", D),
        ("contenus", A),
        ("contenus", D),
        ("agenda", A),
        # Un partage montre le lien d'une publication, souvent le profil d'un mineur (spec 044).
        ("partages", A),
        ("agenda", D),
        ("inscrits", M),
        ("inscrits", E),
        ("fiches_eleves", C),
        ("quiz", A),
        ("quiz", D),
        ("bibliotheque", A),
        ("bibliotheque", D),
        # Le registre des points (spec 036) montre le nom complet et les corrections du bénéficiaire.
        ("points", C),
        # La file montre l'e-mail et le téléphone ; un encadreur actif accédera aux données de ses élèves.
        ("encadreurs", C),
        ("encadreurs", A),
        # La file des clubs montre des données personnelles (nom, établissement, enquêtes de requête).
        ("clubs", C),
        ("clubs", A),
        # Les forums privés montrent des échanges de mineurs (spec 058).
        ("forums", C),
        ("forums", M),
        # L'archive des rapports (spec 038) montre le nom complet des encadreurs auteurs.
        ("rapports", C),
        ("rapports", E),
        # Une carte suspendue coupe l'accès d'une personne (spec 040).
        ("cartes", M),
        # Couper le site à tous, ou changer le référentiel de toute la plateforme (spec 060).
        ("maintenance", M),
        ("referentiel", CR),
        ("referentiel", M),
        # Une annonce s'affiche en popup à tous les visiteurs, sans relecture (spec 069).
        ("annonces", CR),
        ("annonces", M),
        # Les fiches d'inscription montrent les noms, classes et contacts d'élèves mineurs (spec 068).
        ("genie_imhotep", C),
        ("genie_imhotep", A),
        ("genie_imhotep", E),
        # Les demandes montrent le nom complet et l'établissement de la personne (spec 079).
        ("suppressions", C),
        ("suppressions", A),
        ("retraits", C),
        ("retraits", A),
    }
)

# Droits empruntés à un autre module, ou effets qui dépassent le nom du module : dits sous son nom dans la grille.
NOTES: dict[str, str] = {
    "clubs": "Donne aussi la lecture du référentiel, les établissements, leurs doublons et leur fusion.",
    "rapports": "Les pièces jointes d'un rapport demandent aussi « Modération : consulter ».",
    "quiz": "L'export des candidats à la certification demande « Inscrits : exporter ».",
    "points": "Donne aussi la page « Gold » des jeux.",
    "agenda": "Annuler un événement de club demande « Dépublier » ; un événement de l'équipe, « Modifier ».",
    "contenus": "Niveau national seulement. « Approuver » publie sans relecture et choisit l'article à la une ; sans"
    " lui, « Soumettre » envoie l'article en relecture.",
    "inscrits": "Les cartes se suspendent avec « Cartes et QR codes ».",
    "maintenance": "« Modifier » laisse entrer pendant la maintenance, pour la lever ; la page demande « Consulter ».",
    "referentiel": "Les DRE, IESG, axes et types d'activité. Les lire demande « Clubs et DRE : consulter ».",
    "genie_imhotep": "« Créer », la clôture et les joueurs primés : niveau national seulement. Une DRE ne saisit que"
    " les 4 premières phases, entre ses clubs.",
    "bibliotheque": "« Approuver » publie un document aussitôt, sans relecture ; sans lui, on prépare des brouillons.",
    "annonces": "Niveau national seulement. « Créer » et « Modifier » publient sur tout le site, sans relecture.",
    "suppressions": "« Approuver » efface aussi un compte tout de suite depuis la fiche d'un inscrit ; sans lui, cela"
    " crée une demande. La sortie du classement reste au super-administrateur.",
    "retraits": "« Approuver » retire aussi un élève tout de suite depuis la fiche d'un club ; sans lui, cela crée une"
    " demande.",
}

# Ce qui ne se délègue jamais : montré sous la grille, jamais cochable (spec 059 et 060).
RESERVES: tuple[tuple[str, str, str], ...] = (
    (
        "collaborateurs",
        "Collaborateurs",
        "Inviter, modifier, suspendre, révoquer, double authentification, nommer ou retirer un super-administrateur.",
    ),
    ("roles", "Rôles", "Créer, modifier, dupliquer, désactiver."),
    (
        "classement",
        "Gestion du classement",
        (
            "Sortir, maintenir ou réafficher une personne, valider une baisse de points ; corriger les points, le"
            " barème, les semestres, les années et les clôtures."
        ),
    ),
)


def droit_existe(module: str, action: Action) -> bool:
    return module in MODULES and action in MODULES[module][1]


def tous_les_droits() -> set[tuple[str, Action]]:
    return {(module, action) for module, (_, actions) in MODULES.items() for action in actions}


class RoleDepart(StrEnum):
    admin_national = "admin_national"
    moderateur = "moderateur"
    gestionnaire_contenus = "gestionnaire_contenus"
    gestionnaire_pedagogique = "gestionnaire_pedagogique"
    gestionnaire_clubs = "gestionnaire_clubs"
    gestionnaire_agenda = "gestionnaire_agenda"
    analyste = "analyste"


LIBELLES_ROLES: dict[RoleDepart, str] = {
    RoleDepart.admin_national: "Administrateur national",
    RoleDepart.moderateur: "Modérateur éditorial",
    RoleDepart.gestionnaire_contenus: "Gestionnaire de contenus",
    RoleDepart.gestionnaire_pedagogique: "Gestionnaire pédagogique",
    RoleDepart.gestionnaire_clubs: "Gestionnaire des clubs et DRE",
    RoleDepart.gestionnaire_agenda: "Gestionnaire de l'agenda et des campagnes",
    RoleDepart.analyste: "Analyste",
}

_TABLEAU = {("tableau_de_bord", C)}
# Préparer une ressource ; la publier demande « approuver » (spec 073).
_PREPARER_BIBLIOTHEQUE = {("bibliotheque", C), ("bibliotheque", CR), ("bibliotheque", M)}

# Modules ajoutés par la spec 060, puis le championnat (spec 068), les annonces (spec 069) et les demandes (spec 079) :
# aucun rôle ne les reçoit d'office, comme dans leur migration ; le super-administrateur les attribue.
_NOUVEAUX_060 = {"activite", "maintenance", "referentiel", "genie_imhotep", "annonces", "suppressions", "retraits"}

# Préréglages : le super-administrateur ajuste ensuite la grille.
DROITS_DES_ROLES: dict[RoleDepart, set[tuple[str, Action]]] = {
    RoleDepart.admin_national: {(m, a) for m, a in tous_les_droits() if m not in _NOUVEAUX_060},
    RoleDepart.moderateur: _TABLEAU
    | {("moderation", C), ("moderation", A), ("moderation", D), ("contenus", C), ("rapports", C), ("partages", A)}
    | {("forums", C), ("forums", M)},
    RoleDepart.gestionnaire_contenus: _TABLEAU
    | {("contenus", C), ("contenus", CR), ("contenus", M), ("contenus", S)}
    | _PREPARER_BIBLIOTHEQUE,
    RoleDepart.gestionnaire_pedagogique: _TABLEAU
    | {("quiz", C), ("quiz", CR), ("quiz", M), ("quiz", S)}
    | _PREPARER_BIBLIOTHEQUE,
    RoleDepart.gestionnaire_clubs: _TABLEAU
    | {
        ("clubs", C),
        ("clubs", CR),
        ("clubs", M),
        ("clubs", A),
        ("statistiques", C),
        ("encadreurs", C),
        ("encadreurs", A),
    },
    # Spec 041 : il décide aussi des événements proposés par les clubs, dans la file de modération.
    RoleDepart.gestionnaire_agenda: _TABLEAU
    | {("agenda", C), ("agenda", CR), ("agenda", M), ("agenda", S), ("agenda", A), ("agenda", D)}
    | {("moderation", C), ("moderation", A)},
    RoleDepart.analyste: _TABLEAU | {("statistiques", C), ("statistiques", E)},
}
