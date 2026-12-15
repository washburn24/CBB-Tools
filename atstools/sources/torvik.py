"""Bart Torvik's data: the season schedule ("super_sked" CSV, every game with Torvik's line and the result)
and the team ratings ("team_results" CSV, adjusted efficiencies and tempo for every team)."""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from typing import Iterable, Optional

from .. import cache, config, names
from ..models import Game, TeamRating

# Columns of the super_sked CSV that we use (read with a real CSV parser, so quoted commas are safe)
DATE, CONFERENCES, MATCHUP, LINE, AWAY, HOME, RESULT = 1, 2, 3, 4, 8, 14, 24


def schedule_path(season: int) -> Path:
    path = config.TORVIK_DIR / f"{season}_super_sked.csv"
    return cache.refresh(path, config.TORVIK_SCHEDULE_URL.format(season=season), config.max_age_for(season),
                         "Torvik", looks_valid=lambda text: text.count(",") > 1000 and "<html" not in text[:500].lower())


def torvik_date(day: date) -> str:
    """Torvik's date format, e.g. 2/3/24 (strftime's %-m isn't portable to Windows)."""
    return f"{day.month}/{day.day}/{day.year % 100:02d}"


def parse_row(row: list[str]) -> Optional[Game]:
    """One CSV row -> Game, or None for rows that aren't D1 games with a Torvik line."""
    if len(row) <= RESULT or "D2" in row[CONFERENCES]:
        return None
    line = row[LINE].split(",")[0].strip()   # "Georgetown -30.9, 92-62 (98%)" -> "Georgetown -30.9"
    if " -" not in line:
        return None
    favorite, spread = line.rsplit(" -", 1)
    game = Game(date=row[DATE], away=names.to_kenpom(row[AWAY]), home=names.to_kenpom(row[HOME]),
                neutral=" vs. " in row[MATCHUP], torvik_line=line,
                torvik_fav=names.to_kenpom(favorite), torvik_spread=float(spread))
    if row[RESULT].strip():
        winner, score = row[RESULT].rsplit(",", 1)    # "Georgetown, 87-70"
        win_score, loss_score = score.strip().split("-")
        game.winner = names.to_kenpom(winner)
        game.win_score, game.loss_score = int(win_score), int(loss_score)
    return game


def parse_rows(rows: Iterable[list[str]]) -> list[Game]:
    return [game for game in map(parse_row, rows) if game is not None]


def games(season: int, on_date: Optional[str] = None, team: Optional[str] = None) -> list[Game]:
    """D1 games for a season, optionally only those on one date (Torvik format) or involving one team."""
    all_games = parse_rows(csv.reader(cache.read_lines(schedule_path(season))))
    if on_date is not None:
        all_games = [g for g in all_games if g.date == on_date]
    if team is not None:
        wanted = names.to_kenpom(team)
        all_games = [g for g in all_games if wanted in (g.away, g.home)]
    return all_games


def ratings_path(season: int) -> Path:
    if season < config.FIRST_TORVIK_SEASON:
        raise ValueError("Error! Torvik data unsupported before %s" % config.FIRST_TORVIK_SEASON)
    path = config.TORVIK_DIR / f"{season}_team_results.csv"
    return cache.refresh(path, config.TORVIK_TEAMS_URL.format(season=season), config.max_age_for(season),
                         "Torvik ratings", looks_valid=lambda text: text.startswith("rank,team") and "adjoe" in text)


def parse_ratings(rows: Iterable[list[str]]) -> dict[str, TeamRating]:
    """Team name (KenPom naming) -> TeamRating from the team_results CSV, located by its header row."""
    rows = iter(rows)
    # Older seasons' headers quote the last two names together ("Fun Rk, adjt"); split them back apart
    header = [name.strip() for cell in next(rows, []) for name in cell.split(",")]
    try:
        team, off, def_, tempo = (header.index(col) for col in ("team", "adjoe", "adjde", "adjt"))
    except ValueError:
        raise ValueError("Torvik team_results CSV is missing an expected column; header: %s" % header) from None
    ratings = {}
    for row in rows:
        if len(row) <= max(team, off, def_, tempo):
            continue
        o, d = float(row[off]), float(row[def_])
        ratings[names.to_kenpom(row[team])] = TeamRating(net=o - d, off=o, def_=d, tempo=float(row[tempo]))
    return ratings


def ratings(season: int) -> dict[str, TeamRating]:
    return parse_ratings(csv.reader(cache.read_lines(ratings_path(season))))


def team_names(season: int) -> list[str]:
    """Teams in Torvik's season results table, in KenPom naming (used by the name self test)."""
    return list(ratings(season))
