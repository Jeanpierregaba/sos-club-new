"""Coordonnées refusées dans les forums (spec 058, ADR-0017) : téléphone, e-mail, lien, identifiant de réseau social.

Un filtre, pas une garantie : quelqu'un de décidé le contourne. Il évite les échanges de coordonnées ordinaires ; le
signalement et le retrait font le reste. Il se lit sur un texte normalisé (caractères pleine chasse, invisibles).
"""

import re
import unicodedata

from app.comptes.inscription import Refus

MESSAGE = (
    "N'écris pas de numéro de téléphone, d'adresse e-mail, de lien ni d'identifiant de réseau social : protège tes "
    "informations et celles des autres."
)

_JOUR, _NUM_MOIS, _AN = r"(?:0?[1-9]|[12]\d|3[01])", r"(?:0?[1-9]|1[0-2])", r"(?:19|20)\d{2}"
_MOIS = r"janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre"
# Un numéro togolais de mobile : 8 chiffres, dont les deux premiers sont dans ces séries.
_MOBILE = r"(?:7[0-39]|9[0-36-9])"
# Ce qui ressemble à un numéro sans en être un : dates, années, heures, décimales, grands nombres suivis d'une unité.
_ORDINAIRES = re.compile(
    rf"""
    (?<!\d[\s.\-/]) (?<!\d) {_JOUR}\s?([/.\-])\s?{_NUM_MOIS}\s?\1\s?{_AN} (?!\d|[\s.\-/]\d)
    | \b{_AN}\s?[/.\-]\s?{_NUM_MOIS}\s?[/.\-]\s?{_JOUR}\b(?![\s.\-/]\d)
    | \b{_AN}(?:\s?[/\-–]\s?|\s+){_AN}\b(?!\s?\d)
    | \b\d{{1,2}}(?:er)?\s+(?:{_MOIS})(?:\s+{_AN})?
    | \b(?:[01]?\d|2[0-3])\s?h\s?(?:[0-5]\d)?\b
    | \b\d{{1,3}},\d\b(?!,?\d)
    | (?!{_MOBILE}[\s.]\d{{3}}[\s.]\d{{3}}\b)
      (?<!\d[\s.]) \b\d{{1,3}}(?:[\s.]\d{{3}})+\s?(?:de\s)?(?:f\s?cfa|francs?|habitants?|personnes?|élèves?|enfants?|cas|points?|%)
    """,
    re.VERBOSE | re.IGNORECASE,
)
# Huit chiffres ou plus à la suite, quel que soit le signe qui les sépare : espace, point, tiret, barre, étoile… La
# virgule suivie d'une espace et le retour à la ligne séparent des nombres (« 12, 15, 18 »), sauf pour un numéro togolais.
_SEPARATEUR = r"(?:(?!,\s|;|\n)[^\w]|_)"
_TELEPHONE = re.compile(rf"\d(?:{_SEPARATEUR}{{0,6}}\d){{7,}}")
_MOBILE_EN_LISTE = re.compile(rf"(?<!\d){_MOBILE}(?:[\W_]{{1,6}}\d\d){{3}}(?!\d)")
_BOITES = "gmail|yahoo|hotmail|outlook|icloud|live|proton"
_EMAIL = re.compile(
    r"[\w.+\-]\s?@\s?\w{2,}"
    r"|\w\s*[(\[{]\s*(?:at|arobase?|@)\s*[)\]}]\s*\w+"
    rf"|\w\s+(?:at|arobase?)\s+(?:{_BOITES})\b"
    r"|\w\s+arobase?\s+\w{1,60}\s*(?:\.|\s+point\s+)\s*[a-z]{2,}",
    re.IGNORECASE,
)
_DOMAINES = (
    "com|org|net|info|tg|bj|gh|ci|sn|ml|bf|ng|cm|fr|ch|uk|eu|io|app|link|ly|gg|tv|xyz|site|online|shop|dev|africa|gl|cc|"
    "ru|cn|co|tk"
)
# Aussi des mots courants : un lien seulement s'ils sont suivis d'un chemin (« t.me/ama »).
_AMBIGUS = "me|to|in|be|us|ca|ne"
_LIEN = re.compile(
    rf"https?\s*:|\bwww\s*\.|\b[a-z0-9][a-z0-9\-]{{0,62}}\.(?:{_DOMAINES})\b(?=/|\s|$|[,;:!?)\]]|\.(?:\s|$))"
    rf"|\b[a-z0-9][a-z0-9\-]{{0,62}}\s?\.\s?(?:{_AMBIGUS})\s?/"
    # « exemple . com » : une espace avant un point ne s'écrit pas en français.
    rf"|\b[a-z0-9\-]{{2,62}}\s+\.\s*(?:{_DOMAINES})\b|\b[a-z0-9\-]{{2,62}}\.\s+com\b"
    r"|\b[a-z0-9\-]{1,62}(?:\s+point\s+|\s*[(\[]\s*(?:dot|point)\s*[)\]]\s*)(?:com|org|tg|fr)\b",
    re.IGNORECASE,
)
_RESEAUX = r"(?:insta(?:gram)?|snap(?:chat)?|tik[\s\-]?tok|telegram|whats\s?app|facebook|fb|messenger|discord|twitter)"
# Un mot qui a la forme d'un identifiant : un chiffre, un tiret bas ou un point à l'intérieur.
_PSEUDO = r"@?(?:(?=\w*[\d_])[a-z]\w{2,}|(?-i:[a-z0-9_]{2,}\.[a-z0-9_]+))"
_IDENTIFIANT = re.compile(
    rf"(?<![\w.])@\s?[a-z0-9_][a-z0-9_.]{{2,}}"
    rf"|\b{_RESEAUX}\b[\s:=\-–>→'’]*(?:(?:c['’]?est|est|sur|de|le|mon|moi|à|compte|pseudo|id)[\s:]+){{0,3}}{_PSEUDO}"
    rf"|\b{_RESEAUX}\s*(?:[:=]|->|→)\s*@?[\w.]{{3,}}\s*(?:$|[\n,;!])"
    rf"|\bmon\s+(?:compte\s+|pseudo\s+|nom\s+)?(?:sur\s+)?{_RESEAUX}\s*(?:[:=]|->|→|\bc['’]?est\b|\best\b)"
    r"|\b(?:ajoute[zs]?|[ée]cri(?:s|t|vez)|contacte[zs]?|retrouve[zs]?|rejoi(?:ns|gnez)|sui(?:s|vez)|parle[zs]?|"
    rf"appelle[zs]?|joins)[\s\-]*(?:moi|nous)\b.{{0,30}}?\b{_RESEAUX}\b",
    re.IGNORECASE,
)


def normaliser(texte: str) -> str:
    """Pleine chasse, exposants et chiffres entourés ramenés à l'ordinaire, caractères invisibles retirés."""
    texte = unicodedata.normalize("NFKC", texte)
    return "".join(c for c in texte if unicodedata.category(c) not in ("Cf", "Mn", "Me"))


def contient_des_coordonnees(texte: str) -> bool:
    texte = normaliser(texte)
    if _EMAIL.search(texte) or _LIEN.search(texte) or _IDENTIFIANT.search(texte):
        return True
    # Ce qui est ordinaire devient « ; », qui coupe une suite de chiffres. Le « h » d'une heure impossible la relie.
    reste = re.sub(r"(?<=\d)\s?h\s?(?=\d)", " ", _ORDINAIRES.sub(" ; ", texte), flags=re.IGNORECASE)
    return bool(_TELEPHONE.search(reste) or _MOBILE_EN_LISTE.search(reste))


def refuser_les_coordonnees(*textes: str) -> None:
    """Dans le service plutôt que dans le schéma : l'API ne montre pas le détail d'une erreur de saisie, et l'élève doit
    lire pourquoi son message est refusé."""
    if any(contient_des_coordonnees(t) for t in textes):
        raise Refus(MESSAGE, 422)
