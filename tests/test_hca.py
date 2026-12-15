import pytest

from atstools import config
from atstools.sources import hca


def test_credentials_by_position_not_by_at_sign(tmp_path, monkeypatch):
    creds = tmp_path / "creds.txt"
    creds.write_text("me@example.com\np@ssw0rd\n")
    monkeypatch.setattr(config, "CREDS_FILE", creds)
    monkeypatch.delenv("KENPOM_EMAIL", raising=False)
    monkeypatch.delenv("KENPOM_PASSWORD", raising=False)
    assert hca.credentials() == ("me@example.com", "p@ssw0rd")


def test_credentials_from_environment(monkeypatch):
    monkeypatch.setenv("KENPOM_EMAIL", "env@example.com")
    monkeypatch.setenv("KENPOM_PASSWORD", "secret")
    assert hca.credentials() == ("env@example.com", "secret")


def test_past_seasons_use_oldest_stored_copy_shifted(tmp_path, monkeypatch):
    (tmp_path / "HomeCourt2026.csv").write_text("Team,HCA\nKansas,3.7\nIowa,2.3\n")
    (tmp_path / "HomeCourt2027.csv").write_text("Team,HCA\nKansas,4.0\n")
    monkeypatch.setattr(config, "HCA_DIR", tmp_path)
    monkeypatch.setattr(config, "CURRENT_SEASON", 2028)
    monkeypatch.setattr(config, "BORROWED_HCA_MEAN", 3.3)
    # Borrowed 2026 table (average 3.0) moved up 0.3; seasons with their own table are used as stored
    assert hca.home_court(2015) == pytest.approx({"Kansas": 4.0, "Iowa": 2.6})
    assert hca.home_court(2026) == {"Kansas": 3.7, "Iowa": 2.3}
    assert hca.home_court(2027) == {"Kansas": 4.0}


def test_shifted():
    assert hca.shifted({"A": 2.0, "B": 3.0}, 3.0) == pytest.approx({"A": 2.5, "B": 3.5})
    assert hca.shifted({}, 3.0) == {}
