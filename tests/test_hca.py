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


def test_past_seasons_use_oldest_stored_copy(tmp_path, monkeypatch):
    (tmp_path / "HomeCourt2026.csv").write_text("Team,HCA\nKansas,3.7\n")
    (tmp_path / "HomeCourt2027.csv").write_text("Team,HCA\nKansas,4.0\n")
    monkeypatch.setattr(config, "HCA_DIR", tmp_path)
    monkeypatch.setattr(config, "CURRENT_SEASON", 2028)
    assert hca.home_court(2015) == {"Kansas": 3.7}
    assert hca.home_court(2027) == {"Kansas": 4.0}
