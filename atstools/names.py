"""Team name translation. KenPom's current names are the common language for every dataset.

To fix a mismatch, add a row to one of the tables below. Nothing else needs to change.
"""
from __future__ import annotations

import re
from typing import Iterable, Optional

# ---------------------------------------------------------------- Torvik and older KenPom -> current KenPom
# Exact names only. Every name in the cached Torvik and KenPom files from 2002 on was checked against
# the old substring rules, and these are all the names that need translating. If a team is renamed,
# add its old name here; the team name self test lists any names that don't match.
TORVIK_TO_KENPOM = {
    # Torvik spelling -> KenPom spelling
    "Cal St. Northridge": "CSUN",
    "McNeese St.": "McNeese",
    "Nicholls St.": "Nicholls",
    "SIU Edwardsville": "SIUE",
    "Southeast Missouri St.": "Southeast Missouri",
    "UMKC": "Kansas City",
    # Older KenPom (and Torvik) names -> current names
    "Arkansas Little Rock": "Little Rock",
    "College of Charleston": "Charleston",
    "Detroit": "Detroit Mercy",
    "Dixie St.": "Utah Tech",
    "Fort Wayne": "Purdue Fort Wayne",
    "Houston Baptist": "Houston Christian",
    "IPFW": "Purdue Fort Wayne",
    "IUPUI": "IU Indy",
    "LIU Brooklyn": "LIU",
    "Louisiana Lafayette": "Louisiana",
    "New Orleans": "LSU New Orleans",
    "Southwest Missouri St.": "Missouri St.",
    "Southwest Texas St.": "Texas St.",
    "St. Francis PA": "Saint Francis",
    "Texas A&M Commerce": "East Texas A&M",
    "Texas A&M-Commerce": "East Texas A&M",
    "Texas Pan American": "UT Rio Grande Valley",
    "Troy St.": "Troy",
    "Utah Valley St.": "Utah Valley",
}


def to_kenpom(name: str) -> str:
    """Translate a Torvik or historical KenPom team name to the current KenPom name."""
    name = name.replace("\\", "").strip()
    return TORVIK_TO_KENPOM.get(name, name)


# ---------------------------------------------------------------- Vegas (Maddux / BetOnline) -> KenPom
# Vegas names change day to day and there is no history to check against, so these match on part
# of the name. They are checked in order and the first match wins: put more specific rows first.
# Each row is (fragments that must all appear, KenPom name).
VEGAS_FRAGMENTS = (
    (("Central Florida",), "UCF"),
    (("San Antonio",), "UTSA"),
    (("Wilmington",), "UNC Wilmington"),
    (("Greensboro",), "UNC Greensboro"),
    (("Queens",), "Queens"),
    (("Lafayette", "UL"), "Louisiana"),
    (("Monroe",), "Louisiana Monroe"),
    (("Josephs",), "Saint Joseph's"),
    (("St. Johns",), "St. John's"),
    (("Francis PA",), "Saint Francis"),
    (("IPFW",), "Purdue Fort Wayne"),
    (("Saint Mary", "CA"), "Saint Mary's"),
    (("Middle Tenn",), "Middle Tennessee"),
    (("East Tenn",), "East Tennessee St."),
    (("Loyola Maryland",), "Loyola MD"),
    (("Gulf Coast",), "Florida Gulf Coast"),
    (("Coll Of Charleston",), "Charleston"),
    (("Pine Bluff",), "Arkansas Pine Bluff"),
    (("Long Island",), "LIU"),
    (("Indianapolis",), "IU Indy"),
    (("Fullerton",), "Cal St. Fullerton"),
    (("Irvine",), "UC Irvine"),
    (("Albany",), "Albany"),
    (("Edwardsville",), "SIUE"),
    (("Santa Barbara",), "UC Santa Barbara"),
    (("Riverside",), "UC Riverside"),
    (("Cal Poly",), "Cal Poly"),
    (("Mt. St. Mary",), "Mount St. Mary's"),
    (("Detroit",), "Detroit Mercy"),
    (("Milwaukee",), "Milwaukee"),
    (("SE Missouri St",), "Southeast Missouri"),
    (("Rhode Island",), "Rhode Island"),
    (("No. Colorado",), "Northern Colorado"),
    (("MD Baltimore",), "UMBC"),
    (("Asheville",), "UNC Asheville"),
    (("Seattle",), "Seattle"),
    (("MD Eastern",), "Maryland Eastern Shore"),
    (("Northridge",), "CSUN"),
    (("Charlotte",), "Charlotte"),
    (("McNeese",), "McNeese"),
    (("Florida Intl",), "FIU"),
    (("Corpus",), "Texas A&M Corpus Chris"),
    (("Grambling",), "Grambling St."),
    (("Little Rock",), "Little Rock"),
    (("California Baptist",), "Cal Baptist"),
    (("Peter's",), "Saint Peter's"),
    (("Pennsylvania",), "Penn"),
    (("Nicholls",), "Nicholls"),
    (("Green Bay",), "Green Bay"),
    (("Commonwealth",), "VCU"),
    (("Boston U",), "Boston University"),
    (("UMKC",), "Kansas City"),
    (("Bakersfield",), "Cal St. Bakersfield"),
    (("SE Louisiana",), "Southeastern Louisiana"),
)


def vegas_to_kenpom(name: str) -> str:
    """Translate a Vegas (Maddux) team name to the current KenPom name."""
    name = name.replace("\\", "").strip()
    # KenPom abbreviates State as "St."
    if "NC State" in name or "N.C. State" in name:
        name = "N.C. State"
    elif " State" in name:
        name = name.replace("State", "St.")
    elif " St" in name and " St." not in name:
        name = name.replace(" St", " St.")
    if "Miami" in name:
        name = name.replace("Florida", "FL").replace("Ohio", "OH")
    for fragments, kenpom_name in VEGAS_FRAGMENTS:
        if all(fragment in name for fragment in fragments):
            return kenpom_name
    return name


# ---------------------------------------------------------------- Typed names (matchup input) -> KenPom
def _loose_key(name: str) -> str:
    """'Kansas State' and 'kansas st.' -> 'kansas st'; 'Saint Mary's' and 'St Marys' -> 'st marys'."""
    key = re.sub(r"[.'\u2019]", "", name.lower())
    key = re.sub(r"\b(state|saint)\b", "st", key)
    return " ".join(key.split())


def resolve_team(name: str, known: Iterable[str]) -> Optional[str]:
    """A team name as a person typed it -> the matching name in known (KenPom naming), or None.

    Tries, in order: exact, ignoring case, the Torvik/old-name table, then loosely (case, periods,
    apostrophes, and State/Saint vs St.), then the Vegas rules (e.g. "Miami Florida"). A loose match
    that fits more than one team is treated as no match rather than a guess.
    """
    known = set(known)
    name = " ".join(name.replace("\\", "").split())
    if name in known:
        return name
    by_lower = {team.lower(): team for team in known}
    for candidate in (name, to_kenpom(name)):
        if candidate.lower() in by_lower:
            return by_lower[candidate.lower()]
    loose = {}
    for team in known:
        loose.setdefault(_loose_key(team), []).append(team)
    matches = loose.get(_loose_key(name), [])
    if len(matches) == 1:
        return matches[0]
    vegas = vegas_to_kenpom(name)
    return vegas if vegas in known else None
