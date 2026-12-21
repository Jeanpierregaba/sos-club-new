"""La recherche de texte des listes d'administration : sans accents ni majuscules, jokers pris tels quels."""

from sqlalchemy import Text, func, literal
from sqlalchemy.sql.elements import ColumnElement


def _motif(texte: str) -> str:
    """Le texte cherché, au milieu de n'importe quoi : ses `%` et `_` se cherchent tels quels."""
    echappe = texte.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{echappe}%"


def _sans_accents(colonne: ColumnElement) -> ColumnElement:
    return func.lower(func.unaccent(colonne))


def contient(colonne: ColumnElement, texte: str) -> ColumnElement[bool]:
    return _sans_accents(colonne).like(_sans_accents(literal(_motif(texte), Text)), escape="\\")
