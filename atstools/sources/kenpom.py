"""KenPom's front-page ratings table (net rating, offense, defense, tempo for every team)."""
from __future__ import annotations

from pathlib import Path

from .. import cache, config, names
from ..models import TeamRating

# Cell positions in each ratings-table row: rank, team, conference, W-L, net, off, (rank), def, (rank), tempo
TEAM, NET, OFF, DEF, TEMPO = 1, 4, 5, 7, 9


def ratings_path(season: int) -> Path:
    if season < config.FIRST_KENPOM_SEASON:
        raise ValueError("Error! KenPom data unsupported before %s" % config.FIRST_KENPOM_SEASON)
    path = config.KENPOM_DIR / f"kpratings{season}.html"
    return cache.refresh(path, config.KENPOM_RATINGS_URL.format(season=season), config.max_age_for(season),
                         "KenPom", looks_valid=lambda text: "team.php?team=" in text)


def parse_ratings(html: str) -> dict[str, TeamRating]:
    """Team name (current KenPom naming) -> TeamRating, from the ratings page HTML."""
    from bs4 import BeautifulSoup

    ratings = {}
    soup = BeautifulSoup(html, "lxml")
    for first_cell in soup.select("tr > td.hard_left"):
        cells = first_cell.parent.find_all("td", recursive=False)
        link = cells[TEAM].find("a") if len(cells) > TEMPO else None
        if link is None:
            continue
        # Tournament seeds sit in a <span> inside the team cell, so read the link text only
        ratings[names.to_kenpom(link.get_text(strip=True))] = TeamRating(
            net=_number(cells[NET]), off=_number(cells[OFF]), def_=_number(cells[DEF]), tempo=_number(cells[TEMPO]))
    return ratings


def ratings(season: int) -> dict[str, TeamRating]:
    return parse_ratings(cache.read_text(ratings_path(season)))


def _number(cell) -> float:
    return float(cell.get_text(strip=True))
