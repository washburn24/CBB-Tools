"""Data types and the pure math: no files, no network, no printing. Everything here is unit tested."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional, Union

from . import config

# ---------------------------------------------------------------- Data types


@dataclass(frozen=True)
class TeamRating:
    net: float
    off: float
    def_: float
    tempo: float


@dataclass
class Game:
    date: str             # Torvik format, e.g. "2/3/24"
    away: str             # KenPom naming
    home: str             # KenPom naming
    neutral: bool
    torvik_line: str      # Display string, e.g. "Kansas St. -3.5"
    torvik_fav: str       # Torvik favorite, KenPom naming
    torvik_spread: float  # Points, always >= 0
    winner: str = ""      # Empty until the game is played
    win_score: int = 0
    loss_score: int = 0

    @property
    def margin(self) -> int:
        return self.win_score - self.loss_score


@dataclass(frozen=True)
class VegasGame:
    away: str        # KenPom naming
    home: str        # KenPom naming
    favorite: str    # KenPom naming
    spread: str      # As listed, e.g. "-6.5"; "0" for a pick'em; "No line" when there isn't one


# A Vegas spread from the Torvik favorite's perspective, or "No line" / "PK"
VegasValue = Union[float, str]


@dataclass
class ScanResult:
    game: Game
    kenpom: Optional[float]   # From the Torvik favorite's perspective; None if a team wasn't found
    vegas: Optional[VegasValue]   # None if the game isn't today (Vegas lines only exist for today)


@dataclass
class ScanReport:
    label: str                       # "Today", "2/3/24" or a team name
    by_team: bool
    show_vegas: bool
    results: list[ScanResult]
    ratings: dict[str, TeamRating]
    hca: dict[str, float]
    unmatched_vegas: list[str] = field(default_factory=list)
    vegas_error: str = ""            # Why today's line is missing from a team scan, if the download failed


class Record:
    """Straight-up and against-the-spread record for one model's favorites."""

    def __init__(self):
        self.correct = self.ats_wins = self.ats_pushes = 0

    def favorite_won(self, spread: float, margin: int) -> None:
        self.correct += 1
        result = ats_result(spread, margin)
        if result == "W":
            self.ats_wins += 1
        elif result == "P":
            self.ats_pushes += 1

    def __eq__(self, other):
        return isinstance(other, Record) and vars(self) == vars(other)

    def __repr__(self):
        return "Record(correct=%d, ats_wins=%d, ats_pushes=%d)" % (self.correct, self.ats_wins, self.ats_pushes)


@dataclass
class BacktestResult:
    seasons: range
    total_games: int = 0
    disagreements: int = 0
    torvik: Record = field(default_factory=Record)
    kenpom: Record = field(default_factory=Record)


@dataclass
class MatchupResult:
    away: str
    home: str
    neutral: bool
    season: int
    spread: Optional[float]          # KenPom, from the home team's perspective; None if a team wasn't found
    ratings: dict[str, TeamRating]
    hca: dict[str, float]
    torvik_spread: Optional[float] = None   # Torvik, same convention; None if a team wasn't found
    torvik_ratings: dict[str, TeamRating] = field(default_factory=dict)
    typed: tuple[str, str] = ("", "")       # Away and home names as entered, before matching to KenPom names


@dataclass
class VegasRecord:
    """Favorites' (or one team's) record against the spread."""
    label: str
    wins: int = 0
    losses: int = 0
    pushes: int = 0
    team: str = ""
    note: str = ""

    @property
    def total(self) -> int:
        return self.wins + self.losses + self.pushes


# ---------------------------------------------------------------- Seasons and inputs

def season_for_date(token: str) -> int:
    """'2/3/24' -> 2024, '11/10/26' -> 2027 (games from September on belong to next year's season)."""
    try:
        month, day, short_year = (int(part) for part in token.split("/"))
        return config.season_for(date(2000 + short_year, month, day))
    except ValueError:
        raise ValueError("Error! Expected a date like 2/3/24 (got '%s')" % token) from None


def parse_seasons(text, current: int = None) -> range:
    """'2026' -> 2026 only, '2008-2026' -> 2008 through 2026, 'Since 2015' -> 2015 through the current season."""
    current = config.CURRENT_SEASON if current is None else current
    text = str(text).strip()
    try:
        if text.lower().startswith("since"):
            start, end = int(text.split()[1]), current
        elif "-" in text:
            start, end = (int(part) for part in text.split("-"))
        else:
            start = end = int(text)
    except (ValueError, IndexError):
        raise ValueError("Error! Expected a season like 2026, a range like 2008-2026, "
                         "or 'Since 2015' (got '%s')" % text) from None
    if end < start:
        raise ValueError("Error! Descending season ranges are not supported (got '%s')" % text)
    return range(start, end + 1)


def spread_bounds(min_spread=None, max_spread=None) -> tuple[float, float]:
    """Validate a spread window; None falls back to MIN_SPREAD / MAX_SPREAD."""
    lo = float(config.MIN_SPREAD if min_spread is None else min_spread)
    hi = float(config.MAX_SPREAD if max_spread is None else max_spread)
    if lo < 0 or hi < lo:
        raise ValueError("Error! Spread range must satisfy 0 <= min <= max (got %s to %s)" % (lo, hi))
    return lo, hi


# ---------------------------------------------------------------- Models

def ats_result(spread: float, margin: int) -> str:
    """Grade a winning favorite against its spread: 'W' cover, 'P' push, 'L' no cover."""
    points = abs(round(float(spread), 1))
    if points < margin:
        return "W"
    if points == margin:
        return "P"
    return "L"


def kenpom_spread(home: str, away: str, ratings: dict[str, TeamRating], hca: dict[str, float],
                  neutral: bool = False) -> float:
    """KenPom spread from the home team's perspective (negative = home favored). KeyError for unknown teams."""
    h, a = ratings[home], ratings[away]
    spread = (h.net - a.net) * (h.tempo + a.tempo) * (-1 / 200)
    if not neutral:
        spread -= hca.get(home, config.DEFAULT_HCA)
    return spread


def torvik_spread(home: str, away: str, ratings: dict[str, TeamRating], neutral: bool = False,
                  hca: float = config.TORVIK_HCA) -> float:
    """Torvik-style spread from the home team's perspective (negative = home favored). KeyError for unknown teams.

    Each team scores (its adjO x opponent's adjD / league avg efficiency) per 100 possessions, over
    (adjT x opponent's adjT / league avg tempo) possessions. Off a neutral floor, the home team's
    efficiencies improve by hca (offense up, defense allowed down) and the road team's worsen by it.
    """
    h, a = ratings[home], ratings[away]
    avg_eff = sum(r.off for r in ratings.values()) / len(ratings)
    avg_tempo = sum(r.tempo for r in ratings.values()) / len(ratings)
    boost = 0.0 if neutral else hca
    possessions = h.tempo * a.tempo / avg_tempo
    home_points = h.off * (1 + boost) * a.def_ * (1 + boost) / avg_eff * possessions / 100
    away_points = a.off * (1 - boost) * h.def_ * (1 - boost) / avg_eff * possessions / 100
    return away_points - home_points


def kenpom_for_torvik_fav(game: Game, ratings, hca) -> Optional[float]:
    """KenPom spread from the Torvik favorite's perspective (negative = models agree), None if a team is missing."""
    try:
        spread = kenpom_spread(game.home, game.away, ratings, hca, game.neutral)
    except KeyError:
        return None
    return -spread if game.torvik_fav == game.away else spread


def vegas_for_torvik_fav(game: Game, lines: list[VegasGame]) -> VegasValue:
    """Vegas spread from the Torvik favorite's perspective, or "No line" / "PK"."""
    for line in lines:
        if line.favorite in (game.home, game.away):  # First match is today's game if a team plays consecutive days
            if line.spread == "0":
                return "PK"
            if line.spread == "No line":
                return line.spread
            return float(line.spread) if line.favorite == game.torvik_fav else -float(line.spread)
    return "No line"
