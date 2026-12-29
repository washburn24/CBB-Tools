"""Everything that prints. Analysis code returns results; these functions turn them into text.

Color is used only when stdout is a terminal. The GUI redirects stdout to its own writer, which is
not a terminal, so it gets plain text without having to inspect the call stack. NO_COLOR=1 turns
color off in a terminal too, and FORCE_COLOR=1 turns it on when output is piped.
"""
from __future__ import annotations

import os
import sys

from . import config
from .models import BacktestResult, MatchupResult, Record, ScanReport, VegasRecord

MISSING_TEAM_MSG = "ERROR! At least one team not found for this game, check for typos or look at names.py"


# ---------------------------------------------------------------- Low-level output
def use_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    try:
        return sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def status(message: str, end: str = "\n") -> None:
    """Progress and notices; flushed so the GUI and slow loops show them immediately."""
    print(message, end=end, flush=True)


def warn(message: str) -> None:
    if use_color():
        from termcolor import colored
        message = colored(message, color="red", attrs=["bold"], force_color=True)
    print(message, flush=True)


def heading(text: str) -> None:
    if use_color():
        from termcolor import colored
        text = colored(text, color="cyan", attrs=["bold"], force_color=True)
    print(text)


def stat_line(label: str, count: int, total: int) -> None:
    percent = 100 * count / total if total else 0.0
    print("%s %s (%.1f%%)" % (label, count, percent))


def season_label(seasons: range) -> str:
    return str(seasons[0]) if len(seasons) == 1 else f"{seasons[0]}-{seasons[-1]}"


# ---------------------------------------------------------------- Scan
def print_scan(report: ScanReport, verbose: bool = True) -> None:
    for result in report.results:
        game = result.game
        heading("\n▶ %s %s %s" % (game.away, "vs." if game.neutral else "at", game.home))
        if verbose:
            _print_team_detail(game.away, game.home, report.ratings, report.hca, game.neutral)
        if result.kenpom is None:
            print(MISSING_TEAM_MSG + "\n")
            continue
        line = "Torvik: %s, KenPom: %.1f" % (game.torvik_line, result.kenpom)
        if result.vegas is not None:
            vegas = result.vegas if isinstance(result.vegas, str) else "%.1f" % result.vegas
            line += ", BetOnline %s" % vegas
        print(line)

    if report.by_team:
        print("\nTotal Games: %d" % len(report.results))
    else:
        print("\nTotal Games %s: %d" % (report.label, len(report.results)))
        if not report.show_vegas:
            print("Note: Vegas lines are only shown when scanning today's games.")
    home_found = sum(r.game.home in report.ratings for r in report.results)
    away_found = sum(r.game.away in report.ratings for r in report.results)
    if home_found != len(report.results) or away_found != len(report.results):
        warn("Team labeling mismatch: %d home and %d road teams of %d games found in KenPom. "
             "Run the team name self test." % (home_found, away_found, len(report.results)))
    if report.vegas_error:
        warn("Today's Vegas line is unavailable: %s" % report.vegas_error)
    if report.unmatched_vegas:
        print("Vegas teams with no KenPom match (add to names.py): %s" % ", ".join(report.unmatched_vegas))


def _print_team_detail(away, home, ratings, hca, neutral) -> None:
    for team in (away, home):
        if team in ratings:
            print("%s KenPom adjNet: %s" % (team, ratings[team].net))
    if away in ratings and home in ratings:
        print("KenPom home court advantage:", "N/A" if neutral else "%.1f" % hca.get(home, config.DEFAULT_HCA))


# ---------------------------------------------------------------- Backtest
class BacktestPrinter:
    """Streams progress while a backtest runs: every disagreement, or a dot per five of them."""

    def __init__(self, show_disagreements: bool):
        self.show_disagreements = show_disagreements
        self.disagreements = 0

    def on_season(self, season: int) -> None:
        status("\nAnalyzing %s games..." % season, end="")

    def on_disagreement(self, game, kenpom_spread: float) -> None:
        self.disagreements += 1
        if self.show_disagreements:
            status("\n%s Torvik: %s KenPom: %.1f" % (game.date, game.torvik_line, kenpom_spread), end="")
        elif not self.disagreements % 5:
            status(".", end="")


def print_backtest(result: BacktestResult) -> None:
    print("\n\nTotal Games:", result.total_games)
    _print_record("Torvik", result.torvik, result.total_games)
    _print_record("KenPom", result.kenpom, result.total_games)
    stat_line("Different Favorites:", result.disagreements, result.total_games)


def _print_record(name: str, record: Record, total: int) -> None:
    stat_line("%s SU Correct:" % name, record.correct, total)
    stat_line("%s Ws Spread:" % name, record.ats_wins, total)
    stat_line("%s Ls Spread:" % name, total - record.ats_wins - record.ats_pushes, total)
    stat_line("%s Ties:" % name, record.ats_pushes, total)


# ---------------------------------------------------------------- Matchup
def print_matchup(result: MatchupResult) -> None:
    print("")
    for typed, team in zip(result.typed, (result.away, result.home)):
        if typed and typed != team and (team in result.ratings or team in result.torvik_ratings):
            print("Using \"%s\" for \"%s\"" % (team, typed))
    for team in (result.away, result.home):
        if team in result.torvik_ratings:
            print("%s Torvik adjEM: %.1f" % (team, result.torvik_ratings[team].net))
    _print_team_detail(result.away, result.home, result.ratings, result.hca, result.neutral)
    if result.spread is None and result.torvik_spread is None:
        missing = [t for t in (result.away, result.home) if t not in result.ratings and t not in result.torvik_ratings]
        print(MISSING_TEAM_MSG + (" (not found: %s)" % ", ".join(missing) if missing else ""))
        return
    if result.season != config.CURRENT_SEASON:
        print("Season: %d-%d" % (result.season - 1, result.season))
    print("%s %s %s, Torvik: %s, KenPom: %s"
          % (result.away, "vs." if result.neutral else "at", result.home,
             _home_spread_text(result, result.torvik_spread), _home_spread_text(result, result.spread)))


def _home_spread_text(result: MatchupResult, spread) -> str:
    """'Kansas -4.2' from a home-perspective spread, or 'N/A' when a team wasn't found in that source."""
    if spread is None:
        return "N/A"
    return "%s -%.1f" % (result.home if spread < 0 else result.away, abs(spread))


# ---------------------------------------------------------------- Vegas history
def print_vegas(record: VegasRecord) -> None:
    if record.team:
        print(record.team)
    print("Vegas historical ATS statistics for %s" % record.label)
    if record.note:
        print(record.note)
    print("Total Games:", record.total)
    if record.team:
        labels = ("Wins:", "Losses:", "Pushes:")
    else:
        labels = ("Favorites:", "Underdogs:", "Pushes:")
    for label, count in zip(labels, (record.wins, record.losses, record.pushes)):
        stat_line(label, count, record.total)


# ---------------------------------------------------------------- Team name self test
def print_self_test(old_season: int, torvik_missing: list[str], kenpom_missing: list[str]) -> None:
    print("Teams from %d not found in %d data (no longer D1, or renamed):" % (old_season, config.CURRENT_SEASON))
    print("\nMismatched Torvik teams:")
    for team in torvik_missing:
        print(team)
    print("\nMismatched KenPom teams:")
    for team in kenpom_missing:
        print(team)
    print("\nIf any current D1 teams are listed, add their old name to TORVIK_TO_KENPOM in names.py.")
