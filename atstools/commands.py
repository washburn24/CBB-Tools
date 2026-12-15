"""Run an analysis and print it. The CLI and the GUI both call these, so they behave the same."""
from __future__ import annotations

from . import analysis, config, report
from .models import parse_seasons, spread_bounds


def scan(target: str = "today", verbose: bool = True) -> None:
    report.status("Scanning games for %s:" % ("Today" if target.strip().lower() == "today" else target), end="")
    report.print_scan(analysis.scan_games(target), verbose)


def backtest(seasons="%d" % config.CURRENT_SEASON, min_spread=None, max_spread=None,
             show_disagreements: bool = False) -> None:
    seasons = parse_seasons(seasons)
    lo, hi = spread_bounds(min_spread, max_spread)
    report.status("Backtesting analytical models:", end="")
    printer = report.BacktestPrinter(show_disagreements)
    result = analysis.backtest(seasons, lo, hi, on_season=printer.on_season, on_disagreement=printer.on_disagreement)
    report.print_backtest(result)


def matchup(away: str, home: str, neutral: bool = False, season=None) -> None:
    report.print_matchup(analysis.matchup(away, home, neutral, None if season is None else int(season)))


def vegas_history(seasons="%d" % config.CURRENT_SEASON, team: str = "", min_spread=None, max_spread=None) -> None:
    """Favorites' ATS record by spread window, or one team's ATS record when a team is given."""
    seasons = parse_seasons(seasons)
    if team:
        record = analysis.vegas_favorites(seasons, team)
    else:
        record = analysis.vegas_spread_history(seasons, min_spread, max_spread)
    print("")
    report.print_vegas(record)


def team_name_self_test(season) -> None:
    torvik_missing, kenpom_missing = analysis.team_name_self_test(int(season))
    report.print_self_test(int(season), torvik_missing, kenpom_missing)
