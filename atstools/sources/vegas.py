"""Today's Vegas lines (BetOnline's full-game spread, as listed on madduxsports.com)."""
from __future__ import annotations

import json

from .. import config, names, web
from ..models import VegasGame


def parse_lines(html: str) -> list[VegasGame]:
    """Read the JSON the page embeds as `var data = {...}`, in page order, with names left as listed."""
    start = html.find("var data")
    if start < 0:
        raise web.FetchError("Vegas page layout changed: no 'var data' block found")
    try:
        data, _ = json.JSONDecoder().raw_decode(html, html.index("{", start))
    except ValueError as err:
        raise web.FetchError("Vegas page layout changed: %s" % err) from None

    games = []
    for game in data.get("schedulers", []):
        away, _, home = game.get("team_names", "").partition("<br/>")
        line = game.get("odds", {}).get(config.VEGAS_BOOK_ID, {}).get(config.VEGAS_PERIOD, {}).get("ps", {})
        home_spread, away_spread = line.get("home_spread", ""), line.get("away_spread", "")
        if "-" in home_spread:
            favorite, spread = home, home_spread
        else:
            favorite, spread = away, away_spread
        games.append(VegasGame(away=away, home=home, favorite=favorite, spread=spread or "No line"))
    return games


def todays_lines() -> list[VegasGame]:
    """Today's lines with team names translated to KenPom naming."""
    return [VegasGame(away=names.vegas_to_kenpom(g.away), home=names.vegas_to_kenpom(g.home),
                      favorite=names.vegas_to_kenpom(g.favorite), spread=g.spread)
            for g in parse_lines(web.get_text(config.VEGAS_URL))]
