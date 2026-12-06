"""Garde du script de la suite Playwright (spec 066) : il ne touche que la base locale `sosclub_e2e`."""

import pytest

from app import seed_e2e
from app.config import settings


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+asyncpg://sosclub@127.0.0.1:5435/sosclub",
        "postgresql+asyncpg://sosclub@db.exemple.tg:5432/sosclub_e2e",
        "postgresql+asyncpg://sosclub@127.0.0.1:5435/sosclub_e2e_bis",
    ],
)
def test_toute_autre_base_est_refusee(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    monkeypatch.setattr(settings, "database_url", url)
    with pytest.raises(seed_e2e.BaseRefusee):
        seed_e2e.verifier_la_base()


def test_la_base_locale_dediee_est_acceptee(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "database_url", "postgresql+asyncpg://sosclub@127.0.0.1:5435/sosclub_e2e")
    seed_e2e.verifier_la_base()


def test_sans_secrets_le_script_s_arrete(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "database_url", "postgresql+asyncpg://sosclub@127.0.0.1:5435/sosclub_e2e")
    monkeypatch.delenv("E2E_MOT_DE_PASSE", raising=False)
    monkeypatch.setattr("sys.argv", ["seed_e2e", "comptes"])
    assert seed_e2e.main() == 2
