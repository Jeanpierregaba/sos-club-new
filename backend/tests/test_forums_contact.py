"""Le filtre des coordonnées (spec 058) : rien qui permette de joindre un élève hors de la plateforme."""

from typing import Any

import pytest

from app.forums.contact import contient_des_coordonnees


@pytest.mark.parametrize(
    "texte",
    [
        "Appelle-moi au 90 12 34 56",
        "mon numéro : 90123456",
        "+228 90-12-34-56",
        "00228.90.12.34.56",
        "9 0 1 2 3 4 5 6",
        "(90) 12.34.56",
        "ecris a ama@gmail.com",
        "ama at gmail point com",
        "ama (arobase) gmail.com",
        "va voir https://exemple.org/page",
        "www.exemple.tg",
        "exemple.com",
        "wa.me/22890123456",
        "mon insta c'est @ama_golfe",
        "ajoute moi sur whatsapp",
        "snap : amadu228",
        "TikTok: ama.golfe",
        "９０１２３４５６",
        "9️⃣0️⃣1️⃣2️⃣3️⃣4️⃣5️⃣6️⃣",
        "90:12:34:56",
        "90–12–34–56",
        "90‑12‑34‑56",
        "90|12|34|56",
        "90*12*34*56",
        "90'12'34'56",
        "90     12     34     56",
        "90, 12, 34, 56",
        "90\n12\n34\n56",
        "90.12.1956",
        "90h12 34h56",
        "90 123 456 cas",
        "90.123.456 F CFA",
        "mon insta ama_lome",
        "snap ama228",
        "insta ama.k",
        "insta : amagolfe",
        "mon insta c'est amagolfe",
        "suis-moi sur insta",
        "Tik-Tok: ama.golfe",
        "t . me/ama",
        "t.me /ama",
        "exemple . com",
        "ama@gmail",
        "ama [arobase] gmail",
        "exemple.co",
        "exemple.tk",
        "90\u200b12\u200b34\u200b56",
    ],
)
def test_une_coordonnee_est_refusee(texte: str) -> None:
    assert contient_des_coordonnees(texte)


@pytest.mark.parametrize(
    "texte",
    [
        "Nous avons sensibilisé 120 élèves en 3 jours.",
        "Le 12/03/2026 à 14 h 30, nous étions 45.",
        "La cérémonie du 2 décembre 2026 a réuni 1 250 personnes.",
        "Il faut se laver les mains : avant, après, etc. Et toi ?",
        "Salut à tous ! Qu'en pensez-vous ?",
        "Bois 1,5 l d'eau par jour.",
        "C'est bien.Merci beaucoup",
        "L'année scolaire 2026-2027 commence.",
        "On a dépisté 25, 30 puis 45 élèves.",
        "TikTok est dangereux pour la santé.",
        "Instagram est addictif",
        "WhatsApp est utile pour s'organiser.",
        "Facebook : attention aux rumeurs",
        "Écris les dangers de Facebook",
        "Le signal est clair : il faut boire.",
        "Un point info est prévu lundi.",
        "Nos notes : 12, 15, 18, 20.",
        "Scores : 10, 12, 14, 16 et 18",
        "2024 2025",
        "12 000 000 de personnes",
        "Score 3-1, 2-0, 4-2, 1-1",
        "IMC 18,5 - 24,9 - 29,9",
        "De 8 h 30 à 17 h, pause à 12h15.",
        "1. Se laver\n2. Se sécher\n3. Recommencer",
        "J'ai vu ça sur YouTube et sur TikTok hier soir.",
    ],
)
def test_un_texte_ordinaire_passe(texte: str) -> None:
    assert not contient_des_coordonnees(texte)


def test_le_refus_explique(s: Any) -> None:
    from tests.forums import CLUB, ecrire, ouvrir

    forum = ouvrir(s["nav_encadreur"])["id"]
    refus = ecrire(s["nav_membre"], CLUB, forum, "Appelle-moi au 90 12 34 56")
    assert refus.status_code == 422
    assert "numéro de téléphone" in refus.json()["detail"]


@pytest.fixture
def s(
    client: Any, creer_eleve: Any, creer_club: Any, creer_encadreur: Any, creer_collaborateur: Any, en_base: Any
) -> Any:
    from tests.forums import scene

    return scene(client, creer_eleve, creer_club, creer_encadreur, creer_collaborateur, en_base)
