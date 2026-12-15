"""KenPom's team-specific home court advantage (behind KenPom's paywall, fetched with kenpompy).

KenPom has no HCA history, so past seasons use the stored copy for that season if there is one,
otherwise the oldest copy available, shifted so its average is config.BORROWED_HCA_MEAN. The current season
is refreshed once a day when credentials are available.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Optional

from .. import cache, config, report

_warned_no_credentials = False


def credentials() -> Optional[tuple[str, str]]:
    """KenPom login from KENPOM_EMAIL / KENPOM_PASSWORD, else secure/creds.txt (email line 1, password line 2)."""
    email, password = os.environ.get("KENPOM_EMAIL"), os.environ.get("KENPOM_PASSWORD")
    if email and password:
        return email, password
    try:
        lines = [line.strip() for line in config.CREDS_FILE.read_text().splitlines() if line.strip()]
    except OSError:
        return None
    if len(lines) < 2:
        report.warn("\nWARNING! %s should have the KenPom email on line 1 and password on line 2." % config.CREDS_FILE)
        return None
    return lines[0], lines[1]


def path_for(season: int) -> Path:
    return config.HCA_DIR / f"HomeCourt{season}.csv"


def stored_seasons() -> list[int]:
    return sorted(int(p.stem.removeprefix("HomeCourt")) for p in config.HCA_DIR.glob("HomeCourt*.csv")
                  if p.stem.removeprefix("HomeCourt").isdigit())


def home_court(season: int) -> dict[str, float]:
    """Team -> home court advantage in points for a season."""
    path = path_for(season)
    if season < config.CURRENT_SEASON:
        if not path.exists():
            older = stored_seasons()
            if not older:
                raise FileNotFoundError("No home court data found in %s" % config.HCA_DIR)
            return shifted(read(path_for(older[0])), config.BORROWED_HCA_MEAN)
        return read(path)

    if cache.is_stale(path, config.HCA_MAX_AGE):
        _refresh(path)
    if not path.exists():  # Nothing for this season yet: fall back to the newest stored season
        stored = stored_seasons()
        if not stored:
            raise FileNotFoundError("No home court data found in %s" % config.HCA_DIR)
        path = path_for(stored[-1])
    return read(path)


def shifted(table: dict[str, float], mean: float) -> dict[str, float]:
    """The same table moved up or down so its average is mean; each team keeps its difference from average."""
    if not table:
        return table
    offset = mean - sum(table.values()) / len(table)
    return {team: value + offset for team, value in table.items()}


def read(path: Path) -> dict[str, float]:
    with open(path, newline="", encoding="utf-8") as f:
        return {row["Team"]: float(row["HCA"]) for row in csv.DictReader(f) if row.get("HCA")}


def _refresh(path: Path) -> None:
    global _warned_no_credentials
    login_details = credentials()
    if login_details is None:
        if not _warned_no_credentials:
            _warned_no_credentials = True
            report.warn("\nWARNING! No KenPom credentials found, using the last stored home court data.")
            report.status("For live home court data, set KENPOM_EMAIL and KENPOM_PASSWORD, or create %s\n"
                          "with your KenPom email on the first line and password on the second "
                          "(then run 'chmod 600' on it)." % config.CREDS_FILE)
        return
    report.status("\nFetching updated home court advantage numbers from paywalled KenPom data...", end="")
    try:
        from kenpompy.misc import get_hca
        from kenpompy.utils import login
        table = get_hca(login(*login_details))
        if "Team" not in table.columns or "HCA" not in table.columns or table.empty:
            raise ValueError("unexpected table layout")
    except Exception as err:  # Login failures and page changes surface as many exception types
        report.warn("\nWARNING! Could not fetch home court data (%s), using the last stored copy." % err)
        return
    cache.write_atomic(path, table.to_csv(index=False))
