"""Backtest results on the stored historical data, recorded from the original code before the refactor.

Skipped when the stored data isn't present. If a past season's data is re-downloaded (Torvik or
KenPom revised it), these numbers can legitimately change: re-record them after checking why.
"""
import pytest

from atstools import analysis, config
from atstools.models import Record


def _has_data(seasons):
    return all((config.TORVIK_DIR / f"{s}_super_sked.csv").exists() and
               (config.KENPOM_DIR / f"kpratings{s}.html").exists() for s in seasons)


def _record(correct, wins, pushes):
    r = Record()
    r.correct, r.ats_wins, r.ats_pushes = correct, wins, pushes
    return r


@pytest.mark.parametrize("seasons,lo,hi,expected", [
    # KenPom numbers re-recorded when DEFAULT_HCA went from 2.9 to 3.3 and seasons before 2026 began using the
    # borrowed home court table shifted to average 3.3 (BORROWED_HCA_MEAN). Torvik numbers are unchanged.
    (range(2010, 2013), 3, 7.5, (5211, 5, (3828, 2828, 26), (3825, 2820, 27))),
    (range(2008, 2027), 0, 90, (103125, 4383, (78680, 54166, 419), (79165, 54872, 434))),
])
def test_backtest_matches_original(seasons, lo, hi, expected):
    if not _has_data(seasons):
        pytest.skip("stored season data not present")
    result = analysis.backtest(seasons, lo, hi)
    total, disagreements, torvik, kenpom = expected
    assert (result.total_games, result.disagreements) == (total, disagreements)
    assert result.torvik == _record(*torvik)
    assert result.kenpom == _record(*kenpom)
