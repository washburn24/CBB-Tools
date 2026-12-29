from datetime import date

import pytest

from atstools import analysis, report, web
from atstools.models import Game, TeamRating, VegasGame

TODAY = date(2026, 12, 29)
RATINGS = {team: TeamRating(net=net, off=100 + net, def_=100, tempo=70)
           for team, net in (("Kansas", 20), ("Iowa", 10), ("Duke", 25))}


def _game(day, away, home, fav):
    return Game(date=day, away=away, home=home, neutral=False, torvik_line=f"{fav} -5.0", torvik_fav=fav,
                torvik_spread=5.0)


SEASON = [_game("12/20/26", "Kansas", "Duke", "Duke"), _game("12/29/26", "Iowa", "Kansas", "Kansas"),
          _game("1/5/27", "Duke", "Kansas", "Kansas")]


@pytest.fixture
def scan(monkeypatch):
    """Scan with stubbed sources; scan.fetches counts Vegas downloads and scan.error makes them fail."""
    def games(season, on_date=None, team=None):
        return [g for g in SEASON if on_date in (None, g.date) and team in (None, g.away, g.home)]

    def lines():
        run.fetches += 1
        if run.error:
            raise run.error
        return [VegasGame("Iowa", "Kansas", "Kansas", "-6.5"), VegasGame("Mystery", "Nowhere", "Nowhere", "-1")]

    def run(target):
        return analysis.scan_games(target, today=TODAY)

    run.fetches, run.error = 0, None
    monkeypatch.setattr(analysis.kenpom, "ratings", lambda season: RATINGS)
    monkeypatch.setattr(analysis.hca, "home_court", lambda season: {})
    monkeypatch.setattr(analysis.torvik, "games", games)
    monkeypatch.setattr(analysis.vegas, "todays_lines", lines)
    return run


def test_team_scan_shows_vegas_for_todays_game_only(scan, capsys):
    result = scan("Kansas")
    assert [r.vegas for r in result.results] == [None, -6.5, None]
    assert result.unmatched_vegas == []
    report.print_scan(result)
    out = capsys.readouterr().out
    assert out.count("BetOnline") == 1 and "BetOnline -6.5" in out


def test_team_not_playing_today_skips_the_vegas_download(scan):
    assert [r.vegas for r in scan("Duke").results] == [None, None]
    assert scan.fetches == 0


def test_vegas_outage_does_not_break_a_team_scan(scan, capsys):
    scan.error = web.FetchError("site down")
    result = scan("Kansas")
    assert [r.vegas for r in result.results] == [None, None, None]
    report.print_scan(result)
    captured = capsys.readouterr()
    assert "site down" in captured.out + captured.err
    with pytest.raises(web.FetchError):
        scan("today")


def test_today_and_date_scans(scan):
    result = scan("today")
    assert [r.vegas for r in result.results] == [-6.5]
    assert result.unmatched_vegas == ["Mystery", "Nowhere"]
    assert [r.vegas for r in scan("12/20/26").results] == [None]
