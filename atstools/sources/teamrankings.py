"""Historical Vegas results from teamrankings.com (works for most sports, not just college basketball).

TeamRankings only supports single seasons or "since season X" through today, so a range always
runs to the current season.
"""
from __future__ import annotations

from .. import config, web
from ..models import VegasRecord

TWO_YEAR_SEASONS = ("ncb", "nba")   # Seasons named like 2025_2026 rather than 2026


def _table_rows(html: str) -> list[list[str]]:
    from bs4 import BeautifulSoup

    table = BeautifulSoup(html, "lxml").find("table")
    if table is None:
        raise web.FetchError("TeamRankings page layout changed: no table found")
    return [[cell.get_text(strip=True) for cell in tr.find_all("td")] for tr in table.find_all("tr")
            if tr.find("td")]


def _record(text: str) -> tuple[int, int, int]:
    wins, losses, pushes = (int(part) for part in text.split("-"))
    return wins, losses, pushes


def _range_note(seasons: range) -> str:
    if len(seasons) > 1 and seasons[-1] != config.CURRENT_SEASON:
        return "Note: TeamRankings ranges always run through the current season (%d)." % config.CURRENT_SEASON
    return ""


def _label(seasons: range) -> str:
    return str(seasons[0]) if len(seasons) == 1 else "%d-%d" % (seasons[0], config.CURRENT_SEASON)


# ---------------------------------------------------------------- Favorites by closing spread
def spread_history_url(sport: str, seasons: range) -> str:
    first = seasons[0] - 1   # The site labels seasons by the year they start
    season_filter = "since_%d" % first if len(seasons) > 1 else str(first)
    return f"{config.TEAMRANKINGS_URL}/{sport}/odds-history/results/?season-filter={season_filter}"


def parse_spread_history(html: str, min_spread: float, max_spread: float) -> tuple[int, int, int]:
    """Favorites' ATS wins, losses and pushes for closing spreads within the window.

    Rows are listed from the favorite's side (negative) through the underdog's side (positive). Each
    game appears on both sides, so only the underdog side (spread >= 0) is counted, with its cover
    record flipped to the favorite's view.
    """
    wins = losses = pushes = 0
    for cells in _table_rows(html):
        # Closing Spread, Game Count, Win Record, Win %, Average MOV, Cover Record, Cover %
        if len(cells) < 6:
            continue
        if min_spread <= float(cells[0]) <= max_spread:
            dog_wins, dog_losses, dog_pushes = _record(cells[5])
            wins, losses, pushes = wins + dog_losses, losses + dog_wins, pushes + dog_pushes
    return wins, losses, pushes


def spread_history(seasons: range, min_spread: float, max_spread: float, sport: str = "ncb") -> VegasRecord:
    html = web.get_text(spread_history_url(sport, seasons))
    wins, losses, pushes = parse_spread_history(html, min_spread, max_spread)
    return VegasRecord(label=_label(seasons), wins=wins, losses=losses, pushes=pushes, note=_range_note(seasons))


# ---------------------------------------------------------------- ATS trends (favorites, or one team)
def trends_url(sport: str, seasons: range, team: str = "", line_type: str = "ats") -> str:
    """A range asks for "since its first season", e.g. 2020-2027 -> yearly_since_2019_2020."""
    situation = "all_games" if team else "is_fav"
    first = seasons[0]
    season_text = "%d_%d" % (first - 1, first) if sport in TWO_YEAR_SEASONS else str(first)
    prefix = "yearly_mlb_" if sport == "mlb" else "yearly_"
    if len(seasons) > 1:
        prefix += "since_"
    return f"{config.TEAMRANKINGS_URL}/{sport}/trends/{line_type}_trends/?sc={situation}&range={prefix}{season_text}"


def teamrankings_name(team: str) -> str:
    """KenPom -> TeamRankings naming for the cases that differ systematically ("Kansas St." -> "Kansas St")."""
    return team.replace("St.", "St").replace("State", "St")


def parse_trends(html: str, team: str = "") -> tuple[int, int, int]:
    """Sum the ATS Record column for every team, or for just the named team (TeamRankings naming)."""
    wins = losses = pushes = 0
    for cells in _table_rows(html):
        # Team, ATS Record, Cover %, MOV, ATS +/-
        if len(cells) < 2 or (team and cells[0] != team):
            continue
        w, l, p = _record(cells[1])
        wins, losses, pushes = wins + w, losses + l, pushes + p
    return wins, losses, pushes


def favorites_record(seasons: range, team: str = "", sport: str = "ncb") -> VegasRecord:
    """ATS record of all favorites, or of one team in all its games."""
    tr_team = teamrankings_name(team) if team else ""
    wins, losses, pushes = parse_trends(web.get_text(trends_url(sport, seasons, tr_team)), tr_team)
    note = _range_note(seasons)
    if team and wins + losses + pushes == 0:
        note = (note + "\n" if note else "") + "No games found for '%s' (TeamRankings naming, e.g. 'Kansas St')." % tr_team
    return VegasRecord(label=_label(seasons), wins=wins, losses=losses, pushes=pushes, team=tr_team, note=note)
