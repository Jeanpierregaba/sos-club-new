"""Erreurs communes à la gestion des accès (specs 015 et 059)."""


class Refus(Exception):
    """Le message est destiné au super-administrateur."""

    def __init__(self, message: str, statut: int = 409) -> None:
        super().__init__(message)
        self.statut = statut


class Introuvable(Exception):
    pass
