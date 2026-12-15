import pytest

from atstools.names import to_kenpom, vegas_to_kenpom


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
