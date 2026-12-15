import pytest

from atstools.names import resolve_team, to_kenpom, vegas_to_kenpom


@pytest.mark.parametrize("name,expected", [
    ("Nicholls St.", "Nicholls"), ("UMKC", "Kansas City"), ("IPFW", "Purdue Fort Wayne"),
    ("New Orleans", "LSU New Orleans"), ("Kansas", "Kansas"), ("Saint Mary's", "Saint Mary's"),
    # The old substring rules turned these into other schools; exact matching leaves them alone
    ("Southern New Orleans", "Southern New Orleans"), ("Detroit Mercy", "Detroit Mercy"),
])
def test_to_kenpom(name, expected):
    assert to_kenpom(name) == expected


@pytest.mark.parametrize("name,expected", [
    ("Kansas State", "Kansas St."), ("Youngstown State", "Youngstown St."), ("Middle Tenn St", "Middle Tennessee"),
    ("NC State", "N.C. State"), ("Miami Florida", "Miami FL"), ("Miami Ohio", "Miami OH"),
    ("Coll Of Charleston", "Charleston"), ("Charleston Southern", "Charleston Southern"),
    ("Queens NC", "Queens"), ("UL Lafayette", "Louisiana"), ("Wisc Milwaukee", "Milwaukee"),
    ("Mt. St. Mary's", "Mount St. Mary's"), ("NC Greensboro", "UNC Greensboro"), ("Kansas", "Kansas"),
])
def test_vegas_to_kenpom(name, expected):
    assert vegas_to_kenpom(name) == expected


KNOWN = {"Kansas", "Kansas St.", "N.C. State", "Saint Mary's", "St. John's", "Mount St. Mary's", "Kansas City",
         "Miami FL", "Miami OH", "Ohio St.", "Iowa St."}


@pytest.mark.parametrize("typed,expected", [
    ("Kansas", "Kansas"), ("Kansas State", "Kansas St."), ("kansas st", "Kansas St."), ("KANSAS ST.", "Kansas St."),
    ("  Kansas   State ", "Kansas St."), ("NC State", "N.C. State"), ("North Carolina State", None),
    ("St. Mary's", "Saint Mary's"), ("Saint Marys", "Saint Mary's"), ("Saint John's", "St. John's"),
    ("Mount Saint Mary's", "Mount St. Mary's"), ("UMKC", "Kansas City"), ("Miami Florida", "Miami FL"),
    ("Ohio State", "Ohio St."), ("Kansas Tech", None), ("Iowa", None),
])
def test_resolve_team(typed, expected):
    assert resolve_team(typed, KNOWN) == expected


def test_resolve_team_never_guesses_between_two_teams():
    assert resolve_team("St Francis", {"St. Francis", "Saint Francis"}) is None
