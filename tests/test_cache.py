import os
import time
from datetime import timedelta

import pytest

from atstools import cache, web


def test_read_lines_decodes_legacy_bytes_literals(tmp_path):
    legacy = tmp_path / "legacy.csv"
    legacy.write_text("b'Saint Mary\\'s,1/2/24,x\\n'\nb\"St. John's,1/3/24,y\\n\"\n")
    assert list(cache.read_lines(legacy)) == ["Saint Mary's,1/2/24,x", "St. John's,1/3/24,y"]
    modern = tmp_path / "modern.csv"
    modern.write_text("a,b\nc,d\n")
    assert list(cache.read_lines(modern)) == ["a,b", "c,d"]


def test_failed_download_keeps_the_existing_copy(tmp_path, monkeypatch, capsys):
    path = tmp_path / "data.csv"
    path.write_text("good data")
    old = time.time() - 10 * 86400
    os.utime(path, (old, old))

    def fail(url):
        raise web.FetchError("HTTP 503")
    monkeypatch.setattr(web, "get_text", fail)
    assert cache.refresh(path, "https://example.invalid", timedelta(hours=1), "Test") == path
    assert path.read_text() == "good data"
    assert "HTTP 503" in capsys.readouterr().out


def test_invalid_download_keeps_the_existing_copy(tmp_path, monkeypatch):
    path = tmp_path / "data.csv"
    path.write_text("good data")
    os.utime(path, (0, 0))
    monkeypatch.setattr(web, "get_text", lambda url: "<html>Checking your browser...</html>")
    cache.refresh(path, "https://example.invalid", timedelta(hours=1), "Test", looks_valid=lambda t: "," in t)
    assert path.read_text() == "good data"


def test_missing_file_with_failed_download_raises(tmp_path, monkeypatch):
    def fail(url):
        raise web.FetchError("offline")
    monkeypatch.setattr(web, "get_text", fail)
    with pytest.raises(web.FetchError):
        cache.refresh(tmp_path / "missing.csv", "https://example.invalid", timedelta(hours=1), "Test")


def test_fresh_file_is_not_downloaded(tmp_path, monkeypatch):
    path = tmp_path / "fresh.csv"
    path.write_text("fresh")
    monkeypatch.setattr(web, "get_text", lambda url: pytest.fail("should not download"))
    cache.refresh(path, "https://example.invalid", timedelta(hours=1), "Test")


def test_successful_download_replaces_file(tmp_path, monkeypatch):
    path = tmp_path / "sub" / "data.csv"
    monkeypatch.setattr(web, "get_text", lambda url: "new,data")
    cache.refresh(path, "https://example.invalid", timedelta(hours=1), "Test")
    assert path.read_text() == "new,data"
    assert [p.name for p in path.parent.iterdir()] == ["data.csv"]  # No temp files left behind


def test_write_atomic_keeps_normal_permissions(tmp_path):
    path = tmp_path / "new.csv"
    cache.write_atomic(path, "x")
    assert path.stat().st_mode & 0o777 == 0o644
    path.chmod(0o640)
    cache.write_atomic(path, "y")
    assert path.stat().st_mode & 0o777 == 0o640
