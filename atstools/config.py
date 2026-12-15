"""Settings shared by every module: seasons, paths, cache ages, URLs and limits.

Paths are resolved from this file, so the tools work from any current directory.
Two environment variables override the defaults:
    ATS_SEASON    pin the "current" season (e.g. 2027) instead of deriving it from today
    ATS_DATA_DIR  keep cached data somewhere other than <project>/local
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path


def season_for(day: date) -> int:
    """College basketball season a date belongs to: games from September on count toward next year."""
    return day.year + 1 if day.month > 8 else day.year


# ---------------------------------------------------------------- Seasons
CURRENT_SEASON = int(os.environ.get("ATS_SEASON") or season_for(date.today()))
FIRST_TORVIK_SEASON = 2008
FIRST_KENPOM_SEASON = 2002

# ---------------------------------------------------------------- Model constants
# Torvik home court: home team efficiencies x(1 + this), road team x(1 - this). 1.1% best fits Torvik's
# published lines (1.4% overstated the home team by about 0.8 points).
TORVIK_HCA = 0.011
# Generic KenPom home court for teams missing from the per-team table (former D1 teams), keeps backtests from
# breaking. 3.3 is the best flat fit to actual home margins over 2022-2026.
DEFAULT_HCA = 3.3
# Past seasons with no stored KenPom home court table borrow the oldest one, shifted so its average is this
# (keeps each team's difference from average). Beat both the unshifted table and a flat 3.3 in 17 of
# 19 seasons, 2008-2026.
BORROWED_HCA_MEAN = 3.3
MIN_SPREAD = 0.0
MAX_SPREAD = 90.0   # Spreads outside this range are treated as bad data

# ---------------------------------------------------------------- Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("ATS_DATA_DIR") or PROJECT_ROOT / "local")
TORVIK_DIR = DATA_DIR / "Torvik"
KENPOM_DIR = DATA_DIR / "KenPom"
HCA_DIR = DATA_DIR / "HCA"
GUI_SETTINGS_FILE = DATA_DIR / "gui_settings.json"
CREDS_FILE = PROJECT_ROOT / "secure" / "creds.txt"

# ---------------------------------------------------------------- Cache ages
# Local copies are reused until they are older than these, so heavy iteration doesn't hammer the sites.
CURRENT_SEASON_MAX_AGE = timedelta(hours=8)
PAST_SEASON_MAX_AGE = timedelta(days=365)
HCA_MAX_AGE = timedelta(hours=24)
HTTP_TIMEOUT_SECONDS = 30

# ---------------------------------------------------------------- Sources
TORVIK_SCHEDULE_URL = "https://barttorvik.com/{season}_super_sked.csv"
TORVIK_TEAMS_URL = "https://barttorvik.com/{season}_team_results.csv"
KENPOM_RATINGS_URL = "https://kenpom.com/index.php?y={season}"
VEGAS_URL = "https://madduxsports.com/college-basketball-lines.php"
VEGAS_BOOK_ID = "34"     # BetOnline in the page's "odds" list
VEGAS_PERIOD = "1"       # Full game ("2" is first half)
TEAMRANKINGS_URL = "https://www.teamrankings.com"


def max_age_for(season: int) -> timedelta:
    return CURRENT_SEASON_MAX_AGE if season >= CURRENT_SEASON else PAST_SEASON_MAX_AGE
