"""The analyses. Each loads what it needs, computes, and returns a result object; report.py prints it."""
from __future__ import annotations

from datetime import date
from typing import Callable, Optional

from . import config, names, web
from .models import (BacktestResult, Game, MatchupResult, ScanReport, ScanResult, VegasRecord,
                     kenpom_for_torvik_fav, kenpom_spread, season_for_date, spread_bounds,
                     torvik_spread, vegas_for_torvik_fav)
from .sources import hca, kenpom, teamrankings, torvik, vegas


def scan_games(target: str = "today", today: Optional[date] = None) -> ScanReport:
    """Torvik and KenPom for one day's games or one team's season, plus Vegas for any game played today.

    target: "today", a date like "2/3/24", or a team name (KenPom naming).
    """
    today = today or date.today()
    is_today = target.strip().lower() == "today"
    by_team = not is_today and "/" not in target
    if is_today:
        season, on_date, team, label = config.season_for(today), torvik.torvik_date(today), None, "Today"
    elif by_team:
        season, on_date, team, label = config.CURRENT_SEASON, None, target.strip(), target.strip()
    else:
        season, on_date, team, label = season_for_date(target), target.strip(), None, target.strip()

    ratings, home_court = kenpom.ratings(season), hca.home_court(season)
    games, today_text = torvik.games(season, on_date=on_date, team=team), torvik.torvik_date(today)
    show_vegas = is_today or any(game.date == today_text for game in games)
    lines, vegas_error = [], ""
    if show_vegas:
        try:
            lines = vegas.todays_lines()
        except web.FetchError as err:
            if not by_team:
                raise
            show_vegas, vegas_error = False, str(err)  # The rest of the team's season is still worth showing
    results = [ScanResult(game, kenpom_for_torvik_fav(game, ratings, home_court),
                          vegas_for_torvik_fav(game, lines) if show_vegas and game.date == today_text else None)
               for game in games]
    # Only worth listing for a whole day's games; in a team scan they'd nearly all be other teams
    unmatched = [] if by_team else sorted({name for line in lines for name in (line.away, line.home)
                                           if name not in ratings})
    return ScanReport(label=label, by_team=by_team, show_vegas=show_vegas, results=results,
                      ratings=ratings, hca=home_court, unmatched_vegas=unmatched, vegas_error=vegas_error)


def backtest(seasons: range, min_spread=None, max_spread=None,
             on_season: Optional[Callable[[int], None]] = None,
             on_disagreement: Optional[Callable[[Game, float], None]] = None) -> BacktestResult:
    """SU and ATS success of Torvik's and KenPom's favorites over full seasons.

    Ratings are each season's current (or final) ratings, not as of game day.
    """
    min_spread, max_spread = spread_bounds(min_spread, max_spread)
    if seasons[0] < config.FIRST_TORVIK_SEASON:
        raise ValueError("Error! Torvik data unsupported before %s" % config.FIRST_TORVIK_SEASON)
    result = BacktestResult(seasons=seasons)
    for season in seasons:
        ratings, home_court = kenpom.ratings(season), hca.home_court(season)
        if on_season:
            on_season(season)
        for game in torvik.games(season):
            if not (min_spread <= game.torvik_spread <= max_spread) or not game.winner:
                continue
            kp_spread = kenpom_for_torvik_fav(game, ratings, home_court)
            if kp_spread is None or abs(kp_spread) > config.MAX_SPREAD:  # Bad-data guard stays fixed
                continue
            result.total_games += 1
            torvik_fav_won = game.torvik_fav == game.winner
            models_agree = kp_spread < 0
            if torvik_fav_won:
                result.torvik.favorite_won(game.torvik_spread, game.margin)
            if models_agree == torvik_fav_won:  # KenPom's favorite won
                result.kenpom.favorite_won(kp_spread, game.margin)
            if not models_agree:
                result.disagreements += 1
                if on_disagreement:
                    on_disagreement(game, kp_spread)
    return result


def matchup(away: str, home: str, neutral: bool = False, season: int = None) -> MatchupResult:
    """KenPom and Torvik spreads for one game between any two teams (KenPom naming)."""
    season = config.CURRENT_SEASON if season is None else int(season)
    ratings, home_court = kenpom.ratings(season), hca.home_court(season)
    t_ratings = torvik.ratings(season) if season >= config.FIRST_TORVIK_SEASON else {}
    typed = (away, home)
    away, home = (names.resolve_team(team, set(ratings) | set(t_ratings)) or team for team in typed)
    try:
        spread = kenpom_spread(home, away, ratings, home_court, neutral)
    except KeyError:
        spread = None
    t_spread = None
    if t_ratings:
        try:
            t_spread = torvik_spread(home, away, t_ratings, neutral)
        except KeyError:
            pass
    return MatchupResult(away=away, home=home, neutral=neutral, season=season, spread=spread,
                         ratings=ratings, hca=home_court, torvik_spread=t_spread, torvik_ratings=t_ratings,
                         typed=typed)


def vegas_spread_history(seasons: range, min_spread=None, max_spread=None, sport: str = "ncb") -> VegasRecord:
    """Favorites' ATS record by closing spread, for a season or since a season."""
    min_spread, max_spread = spread_bounds(min_spread, max_spread)
    return teamrankings.spread_history(seasons, min_spread, max_spread, sport)


def vegas_favorites(seasons: range, team: str = "", sport: str = "ncb") -> VegasRecord:
    """ATS record of all favorites, or of one team in every game."""
    return teamrankings.favorites_record(seasons, team, sport)


def team_name_self_test(old_season: int) -> tuple[list[str], list[str]]:
    """Teams from an old season that don't exist (by name) in the current season, for Torvik and KenPom."""
    if old_season < config.FIRST_TORVIK_SEASON:
        raise ValueError("Error! Torvik data unsupported before %s" % config.FIRST_TORVIK_SEASON)
    current_torvik = set(torvik.team_names(config.CURRENT_SEASON))
    torvik_missing = [t for t in torvik.team_names(old_season) if t not in current_torvik]
    current_kenpom = kenpom.ratings(config.CURRENT_SEASON)
    kenpom_missing = [t for t in kenpom.ratings(old_season) if t not in current_kenpom]
    return torvik_missing, kenpom_missing
