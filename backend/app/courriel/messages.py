"""Les e-mails de la plateforme, tous rendus par le gabarit commun (spec 030)."""

from app.config import settings
from app.courriel.gabarit import Bouton, Courriel, Section, rendre


def invitation(prenom: str, lien: str, heures: int, invite_par: str) -> Courriel:
    return rendre(
        "Ton accès à l'espace admin des Clubs Santé",
        surtitre="Espace administrateur",
        titre=("Bienvenue dans", "l'équipe"),
        salutation=f"Bonjour {prenom},",
        paragraphes=[
            f"{invite_par} t'invite à rejoindre l'espace d'administration des Clubs Santé SOS Docteur TV.",
            "Pour activer ton compte, ouvre ce lien et choisis ton identifiant et ton mot de passe.",
        ],
        bouton=Bouton("Activer mon compte", lien),
        apres=[
            f"Ce lien ne sert qu'une fois et expire dans {heures} heures.",
            "Aucun mot de passe ne t'est envoyé par e-mail.",
            "Si tu n'attendais pas cette invitation, ignore ce message.",
        ],
    )


def encadreur_active(prenom: str) -> Courriel:
    return rendre(
        "Ton compte encadrant est activé",
        surtitre="Compte encadrant",
        titre=("Ton compte est", "activé"),
        salutation=f"Bonjour {prenom},",
        paragraphes=["L'équipe des Clubs Santé a vérifié ton inscription : ton compte encadrant est maintenant actif."],
        bouton=Bouton("Me connecter", f"{settings.site_origine}/connexion"),
    )


def encadreur_refuse(prenom: str, motif: str) -> Courriel:
    return rendre(
        "Ton inscription d'encadrant",
        surtitre="Compte encadrant",
        titre=("Ton inscription", "à corriger"),
        salutation=f"Bonjour {prenom},",
        paragraphes=[
            "L'équipe des Clubs Santé n'a pas pu valider ton inscription d'encadrant, pour ce motif :",
            motif,
            "Tu peux corriger ton profil et renvoyer ta demande depuis ton espace.",
        ],
        bouton=Bouton("Ouvrir mon espace", f"{settings.site_origine}/mon-espace"),
    )


def changement_etablissement_valide(prenom: str, etablissement: str) -> Courriel:
    return rendre(
        "Ton changement d'établissement est validé",
        surtitre="Compte encadrant",
        titre=("Ton changement est", "validé"),
        salutation=f"Bonjour {prenom},",
        paragraphes=[
            f"L'équipe des Clubs Santé a validé ton changement d'établissement : {etablissement}.",
            "Ton compte encadrant est de nouveau actif et tu as rejoint le club de ton nouvel établissement.",
        ],
        bouton=Bouton("Me connecter", f"{settings.site_origine}/connexion"),
    )


def changement_etablissement_refuse(prenom: str, etablissement: str, motif: str) -> Courriel:
    return rendre(
        "Ton changement d'établissement",
        surtitre="Compte encadrant",
        titre=("Ton changement", "à corriger"),
        salutation=f"Bonjour {prenom},",
        paragraphes=[
            f"L'équipe des Clubs Santé n'a pas validé ton changement d'établissement ({etablissement}), pour ce motif :",
            motif,
            "Tu peux corriger ton établissement et renvoyer ta demande depuis ton espace.",
        ],
        bouton=Bouton("Ouvrir mon espace", f"{settings.site_origine}/mon-espace"),
    )


def suppression_validee(prenom: str, efface_le: str) -> Courriel:
    return rendre(
        "Ta demande de suppression est acceptée",
        surtitre="Ton compte",
        titre=("Ta suppression est", "acceptée"),
        salutation=f"Bonjour {prenom},",
        paragraphes=[
            f"L'équipe des Clubs Santé a accepté la suppression de ton compte : il sera effacé le {efface_le}.",
            "D'ici là, tu peux encore le garder : connecte-toi et choisis « Garder mon compte ».",
        ],
        bouton=Bouton("Me connecter", f"{settings.site_origine}/connexion"),
    )


def code_visiteur(prenom: str, code: str, minutes: int) -> Courriel:
    return rendre(
        f"Ton code de confirmation : {code}",
        surtitre="Compte visiteur",
        titre=("Confirme ton", "adresse e-mail"),
        salutation=f"Bonjour {prenom},",
        paragraphes=["Voici ton code pour confirmer ton compte sur la plateforme des Clubs Santé SOS Docteur TV :"],
        code=code,
        apres=[
            f"Ce code est valable {minutes} minutes. Ne le donne à personne : l'équipe ne te le demandera jamais.",
            "Si tu n'as pas créé de compte, ignore ce message.",
        ],
    )


def lien_mot_de_passe(prenom: str, lien: str, minutes: int) -> Courriel:
    return rendre(
        "Choisis un nouveau mot de passe",
        surtitre="Mot de passe oublié",
        titre=("Un nouveau", "mot de passe"),
        salutation=f"Bonjour {prenom},",
        paragraphes=[
            "Tu as demandé à changer ton mot de passe sur la plateforme des Clubs Santé SOS Docteur TV.",
            "Ouvre ce lien pour en choisir un nouveau :",
        ],
        bouton=Bouton("Choisir mon mot de passe", lien),
        apres=[
            f"Ce lien ne sert qu'une fois et expire dans {minutes} minutes.",
            "Si tu n'as rien demandé, ignore ce message : ton mot de passe ne change pas.",
        ],
    )


def lien_mot_de_passe_collaborateur(prenom: str, lien: str, minutes: int) -> Courriel:
    return rendre(
        "Choisis un nouveau mot de passe",
        surtitre="Espace administrateur",
        titre=("Un nouveau", "mot de passe"),
        salutation=f"Bonjour {prenom},",
        paragraphes=[
            "Un super-administrateur t'envoie ce lien pour l'espace admin des Clubs Santé SOS Docteur TV.",
            "Ouvre-le pour choisir un nouveau mot de passe, que tu es seul à connaître.",
        ],
        bouton=Bouton("Choisir mon mot de passe", lien),
        apres=[
            f"Ce lien ne sert qu'une fois et expire dans {minutes} minutes. D'ici là, ton mot de passe ne change pas.",
            "Si ta double authentification est active, son code te sera toujours demandé à la connexion.",
            "Si tu n'as rien demandé, ignore ce message et préviens un super-administrateur.",
        ],
    )


# Comptes de l'équipe (spec 059) : des avis sans lien, et la confirmation d'une nouvelle adresse.

SURTITRE_ADMIN = "Espace administrateur"
ALERTE = "Si tu n'attendais pas ce changement, préviens tout de suite un autre super-administrateur."


def confirmer_email(prenom: str, lien: str, heures: int) -> Courriel:
    return rendre(
        "Confirme ta nouvelle adresse e-mail",
        surtitre=SURTITRE_ADMIN,
        titre=("Confirme ta", "nouvelle adresse"),
        salutation=f"Bonjour {prenom},",
        paragraphes=[
            "Un super-administrateur a demandé que ton compte des Clubs Santé SOS Docteur TV utilise cette adresse.",
            "Ouvre ce lien, puis clique sur « Confirmer ». D'ici là, rien ne change.",
        ],
        bouton=Bouton("Confirmer mon adresse", lien),
        apres=[
            f"Ce lien ne sert qu'une fois et expire dans {heures} heures.",
            "Après la confirmation, tu devras te reconnecter.",
            "Si tu n'attendais pas ce message, ignore-le.",
        ],
    )


def _avis(sujet: str, titre: tuple[str, str], prenom: str, *paragraphes: str) -> Courriel:
    return rendre(
        sujet,
        surtitre=SURTITRE_ADMIN,
        titre=titre,
        salutation=f"Bonjour {prenom},",
        paragraphes=[*paragraphes, ALERTE],
    )


def email_va_changer(prenom: str) -> Courriel:
    return _avis(
        "L'adresse de ton compte va changer",
        ("Ton adresse", "va changer"),
        prenom,
        "Un super-administrateur a demandé une autre adresse e-mail pour ton compte de l'espace admin.",
        "Elle remplacera celle-ci quand elle aura été confirmée, dans les 24 heures.",
    )


def identifiant_change(prenom: str, identifiant: str) -> Courriel:
    return _avis(
        "Ton identifiant a changé",
        ("Ton nouvel", "identifiant"),
        prenom,
        f"Connecte-toi maintenant à l'espace admin avec l'identifiant {identifiant}, ou avec ton e-mail.",
        "Ton mot de passe et ta double authentification restent les mêmes.",
    )


def super_admin_nomme(prenom: str) -> Courriel:
    return _avis(
        "Tu es super-administrateur",
        ("Tu es", "super-administrateur"),
        prenom,
        "Un super-administrateur t'a donné tous les droits de l'espace admin des Clubs Santé SOS Docteur TV.",
    )


def super_admin_retire(prenom: str) -> Courriel:
    return _avis(
        "Tu n'es plus super-administrateur",
        ("Tes droits", "ont changé"),
        prenom,
        "Tu n'es plus super-administrateur des Clubs Santé SOS Docteur TV. D'autres droits ont pu t'être laissés.",
    )


def double_auth_reinitialisee(prenom: str) -> Courriel:
    return _avis(
        "Ta double authentification a été réinitialisée",
        ("Ta double", "authentification"),
        prenom,
        "Un super-administrateur a réinitialisé la double authentification de ton compte de l'espace admin.",
        "Si tes droits l'exigent, tu la réactiveras à ta prochaine connexion.",
    )


def genie_inscription_envoyee(prenom: str, edition: int, club: str, sections: list[Section], lien: str) -> Courriel:
    """Spec 071 : le récapitulatif de l'inscription envoyée, pour chaque encadrant inscrit sur la fiche."""
    return rendre(
        f"Championnat Génie Imhotep : récapitulatif de l'inscription de {club}",
        surtitre="Championnat Génie Imhotep",
        titre=("Inscription", "envoyée"),
        salutation=f"Bonjour {prenom},",
        paragraphes=[
            f"L'inscription de {club} à la {edition}e édition du Championnat Génie Imhotep a bien été envoyée.",
            "Elle attend maintenant la validation de l'équipe nationale. Tu recevras sa réponse dans ton espace.",
            "Ton nom figure parmi les encadrants de l'équipe : voici ce qui a été envoyé.",
        ],
        sections=sections,
        bouton=Bouton("Voir l'inscription du club", f"{settings.site_origine}{lien}"),
        apres=[
            "Tant que les inscriptions sont ouvertes, un encadrant du club peut encore modifier la fiche.",
            "Chaque nouvel envoi t'adresse un récapitulatif à jour.",
            "Ce message contient les contacts des élèves : ne le transfère pas.",
        ],
    )
