from datetime import date

import pytest

from atstools import config
from atstools.models import (Game, Record, TeamRating, VegasGame, ats_result, kenpom_for_torvik_fav, kenpom_spread,
                             parse_seasons, season_for_date, spread_bounds, torvik_spread, vegas_for_torvik_fav)


def test_season_for():
    assert config.season_for(date(2026, 12, 14)) == 2027
    assert config.season_for(date(2027, 3, 20)) == 2027
    assert config.season_for(date(2026, 9, 1)) == 2027
    assert config.season_for(date(2026, 8, 31)) == 2026


@pytest.mark.parametrize("token,season", [("2/3/24", 2024), ("11/10/26", 2027), ("4/1/08", 2008)])
def test_season_for_date(token, season):
    assert season_for_date(token) == season


def test_season_for_date_rejects_garbage():
    with pytest.raises(ValueError):
        season_for_date("13/45/24")


def test_parse_seasons():
    assert parse_seasons("2026") == range(2026, 2027)
    assert parse_seasons("2008-2010") == range(2008, 2011)
    assert parse_seasons("Since 2020", current=2027) == range(2020, 2028)
    assert parse_seasons(2015) == range(2015, 2016)
    for bad in ("2026-2020", "twenty", "since", ""):
        with pytest.raises(ValueError):
            parse_seasons(bad)


def test_spread_bounds():
    assert spread_bounds() == (config.MIN_SPREAD, config.MAX_SPREAD)
    assert spread_bounds(3, 7.5) == (3.0, 7.5)
    with pytest.raises(ValueError):
        spread_bounds(-1, 5)
    with pytest.raises(ValueError):
        spread_bounds(8, 5)


@pytest.mark.parametrize("spread,margin,result", [(3.5, 4, "W"), (4, 4, "P"), (4.5, 4, "L"), (-3.04, 3, "P"),
                                                   (2.96, 3, "P")])
def test_ats_result(spread, margin, result):
    assert ats_result(spread, margin) == result


def test_record():
    record = Record()
    record.favorite_won(3.5, 10)
    record.favorite_won(10, 10)
    record.favorite_won(12, 10)
    assert (record.correct, record.ats_wins, record.ats_pushes) == (3, 1, 1)


RATINGS = {"Home U": TeamRating(net=10, off=110, def_=100, tempo=70),
           "Road St.": TeamRating(net=0, off=100, def_=100, tempo=70)}


def test_kenpom_spread():
    # (10 - 0) * (70 + 70) / 200 = 7 points, plus home court
    assert kenpom_spread("Home U", "Road St.", RATINGS, {"Home U": 3.0}) == pytest.approx(-10.0)
    assert kenpom_spread("Home U", "Road St.", RATINGS, {}, neutral=False) == pytest.approx(-7 - config.DEFAULT_HCA)
    assert kenpom_spread("Home U", "Road St.", RATINGS, {"Home U": 3.0}, neutral=True) == pytest.approx(-7.0)
    with pytest.raises(KeyError):
        kenpom_spread("Nowhere", "Road St.", RATINGS, {})


def test_torvik_spread():
    # League avg efficiency 105, avg tempo 70 -> 70 possessions; neutral: 110*100/105*0.7 vs 100*100/105*0.7
    home, road = 110 * 100 / 105 * 0.7, 100 * 100 / 105 * 0.7
    assert torvik_spread("Home U", "Road St.", RATINGS, neutral=True) == pytest.approx(road - home)   # about -6.7
    # Home court: home offense and road defense x(1 + hca) for home points; road offense and home defense x(1 - hca)
    hca = config.TORVIK_HCA
    expected = road * (1 - hca) ** 2 - home * (1 + hca) ** 2
    assert torvik_spread("Home U", "Road St.", RATINGS) == pytest.approx(expected)
    assert torvik_spread("Home U", "Road St.", RATINGS, hca=0.0) == pytest.approx(road - home)
    assert torvik_spread("Road St.", "Home U", RATINGS, neutral=True) == pytest.approx(home - road)
    with pytest.raises(KeyError):
        torvik_spread("Nowhere", "Road St.", RATINGS)


def _game(fav="Home U"):
    return Game(date="1/1/27", away="Road St.", home="Home U", neutral=False, torvik_line=f"{fav} -5",
                torvik_fav=fav, torvik_spread=5.0)


def test_kenpom_for_torvik_fav():
    assert kenpom_for_torvik_fav(_game("Home U"), RATINGS, {"Home U": 3.0}) == pytest.approx(-10.0)
    assert kenpom_for_torvik_fav(_game("Road St."), RATINGS, {"Home U": 3.0}) == pytest.approx(10.0)
    missing = Game("1/1/27", "Nowhere", "Home U", False, "Home U -5", "Home U", 5.0)
    assert kenpom_for_torvik_fav(missing, RATINGS, {}) is None


def test_vegas_for_torvik_fav():
    game = _game("Home U")
    assert vegas_for_torvik_fav(game, [VegasGame("Road St.", "Home U", "Home U", "-6.5")]) == -6.5
    assert vegas_for_torvik_fav(game, [VegasGame("Road St.", "Home U", "Road St.", "-1")]) == 1.0
    assert vegas_for_torvik_fav(game, [VegasGame("Road St.", "Home U", "Home U", "0")]) == "PK"
    assert vegas_for_torvik_fav(game, [VegasGame("Road St.", "Home U", "Home U", "No line")]) == "No line"
    assert vegas_for_torvik_fav(game, []) == "No line"
