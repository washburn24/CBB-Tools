import csv
import json

import pytest

from atstools import config
from atstools.sources import kenpom, teamrankings, torvik, vegas

TORVIK_ROWS = [
    # D1 game, played; the line and the result both contain quoted commas
    'Morgan St.Georgetown11-3,11/3/25,MEAC at BE,354 Morgan St. at 76 Georgetown,"Georgetown -30.9, 92-62 (98%)",'
    '21.7,0,0,Morgan St.,97.9,123.0,0.06,0,61.5,Georgetown,115.9,102.1,0.81,1,92.4,69.3,,,1,"Georgetown, 87-70",75.4',
    # Neutral site, not played yet, renamed team on both sides of the translation
    'Nicholls St.UMKC11-5,11/5/25,Slnd vs. Sum,200 Nicholls St. vs. 210 UMKC,"UMKC -1.5, 70-68 (55%)",'
    '50,0,0,Nicholls St.,100,100,0.5,0,65,UMKC,100,100,0.5,0,65,65,,,0,,70',
    # D2 opponent: skipped
    'PaineKennesaw St.11-3,11/3/25,D2 at CUSA,0 Paine at 137 Kennesaw St.,Kennesaw St. (100%),0.1,99,0,Paine,'
    '1,1,1,0,1,Kennesaw St.,1,1,1,1,1,1,,,1,"Kennesaw St., 105-29",78',
]


def test_torvik_parse_rows():
    games = torvik.parse_rows(csv.reader(TORVIK_ROWS))
    assert len(games) == 2
    played, upcoming = games
    assert (played.away, played.home, played.neutral) == ("Morgan St.", "Georgetown", False)
    assert (played.torvik_fav, played.torvik_spread, played.torvik_line) == ("Georgetown", 30.9, "Georgetown -30.9")
    assert (played.winner, played.win_score, played.loss_score, played.margin) == ("Georgetown", 87, 70, 17)
    assert (upcoming.away, upcoming.home, upcoming.neutral) == ("Nicholls", "Kansas City", True)
    assert upcoming.torvik_fav == "Kansas City" and upcoming.winner == ""


def test_torvik_date():
    from datetime import date
    assert torvik.torvik_date(date(2026, 12, 4)) == "12/4/26"
    assert torvik.torvik_date(date(2008, 1, 9)) == "1/9/08"


TORVIK_TEAM_ROWS = [
    "rank,team,conf,record,adjoe,oe Rank,adjde,de Rank,barthag,rank,adjt",
    "1,Michigan,B10,37-3,129.5,4,91.5,1,0.98,1,71.1",
    "300,UMKC,Sum,10-20,100.0,290,110.25,301,0.2,300,66.0",
    "301,Short Row,Ind",
]


def test_torvik_parse_ratings():
    ratings = torvik.parse_ratings(csv.reader(TORVIK_TEAM_ROWS))
    assert set(ratings) == {"Michigan", "Kansas City"}   # Short row skipped, UMKC translated
    michigan = ratings["Michigan"]
    assert (michigan.off, michigan.def_, michigan.tempo) == (129.5, 91.5, 71.1)
    assert michigan.net == pytest.approx(38.0)
    assert ratings["Kansas City"].net == pytest.approx(-10.25)


def test_torvik_parse_ratings_old_header():
    # Pre-2024 files quote "Fun Rk, adjt" as one header cell while the rows have both columns
    rows = ['rank,team,conf,record,adjoe,oe Rank,adjde,de Rank,"Fun Rk, adjt"',
            "1,Kansas,B12,30-5,118.0,5,90.0,3,12,68.5"]
    kansas = torvik.parse_ratings(csv.reader(rows))["Kansas"]
    assert (kansas.off, kansas.def_, kansas.tempo) == (118.0, 90.0, 68.5)


def test_torvik_parse_ratings_rejects_unknown_layout():
    with pytest.raises(ValueError):
        torvik.parse_ratings(csv.reader(["rank,team,conf", "1,Michigan,B10"]))


def test_torvik_ratings_rejects_early_seasons():
    with pytest.raises(ValueError):
        torvik.ratings_path(config.FIRST_TORVIK_SEASON - 1)


KENPOM_HTML = """<table id="ratings-table"><thead><tr><th class="hard_left">Rk</th></tr></thead><tbody>
<tr><td class="hard_left">1</td><td class="next_left"><a href="team.php?team=Michigan">Michigan</a>
 <span class="seed">1</span></td><td class='conf'><a href="conf.php?c=B10">B10</a></td><td class="wl">37-3</td>
<td>+39.70</td><td class="td-left divide">128.2</td><td class="td-right"><span class="seed">4</span></td>
<td class="td-left">88.5</td><td class="td-right"><span class="seed">1</span></td><td class="td-left divide">71.0</td>
<td class="td-right"><span class="seed">22</span></td></tr>
<tr><td class="hard_left">300</td><td class="next_left"><a href="team.php?team=Detroit">Detroit</a></td>
<td class='conf'>Horz</td><td class="wl">5-25</td><td>-12.50</td><td>98.1</td><td>290</td><td>110.6</td><td>301</td>
<td>66.2</td><td>200</td></tr></tbody></table>"""


def test_kenpom_parse_ratings():
    ratings = kenpom.parse_ratings(KENPOM_HTML)
    assert set(ratings) == {"Michigan", "Detroit Mercy"}
    michigan = ratings["Michigan"]
    assert (michigan.net, michigan.off, michigan.def_, michigan.tempo) == (39.7, 128.2, 88.5, 71.0)
    assert ratings["Detroit Mercy"].net == -12.5


def test_kenpom_rejects_early_seasons():
    with pytest.raises(ValueError):
        kenpom.ratings_path(config.FIRST_KENPOM_SEASON - 1)


def _ps(away, home):
    return {"ps": {"away_spread": away, "home_spread": home}}


VEGAS_DATA = {"odds": [], "schedulers": [
    {"team_names": "Queens NC<br/>Sacred Heart", "odds": {"34": {"1": _ps("-6.5", "6.5")}}},
    {"team_names": "Stetson<br/>Cincinnati", "odds": {"34": {"1": _ps("30", "-30")}}},
    {"team_names": "Towson<br/>Howard", "odds": {"34": {"1": _ps("", "")}}},
]}
VEGAS_HTML = "<script>\nvar data = %s;\nvar other = 1;</script>" % json.dumps(VEGAS_DATA)


def test_vegas_parse_lines():
    lines = vegas.parse_lines(VEGAS_HTML)
    assert [(g.favorite, g.spread) for g in lines] == [("Queens NC", "-6.5"), ("Cincinnati", "-30"),
                                                       ("Towson", "No line")]
    assert (lines[0].away, lines[0].home) == ("Queens NC", "Sacred Heart")


def test_vegas_layout_change_is_reported():
    from atstools.web import FetchError
    with pytest.raises(FetchError):
        vegas.parse_lines("<html>no data here</html>")


SPREAD_HTML = """<table><thead><tr><th>Closing Spread</th></tr></thead><tbody>
<tr><td>-3.5</td><td>100</td><td>60-40-0</td><td class="x">60%</td><td>2.0</td><td>48-50-2</td><td class="x">49%</td></tr>
<tr><td>0</td><td>10</td><td>5-5-0</td><td>50%</td><td>0</td><td>5-5-0</td><td>50%</td></tr>
<tr><td>3.5</td><td>100</td><td>40-60-0</td><td>40%</td><td>-2.0</td><td>50-48-2</td><td>51%</td></tr>
<tr><td>12</td><td>20</td><td>2-18-0</td><td>10%</td><td>-11</td><td>9-11-0</td><td>45%</td></tr>
</tbody></table>"""


def test_spread_history_counts_underdog_rows_from_the_favorites_side():
    # Underdog rows 0, 3.5 and 12: dog covers 5+50+9 = favorites' losses; dog failures are favorites' wins
    assert teamrankings.parse_spread_history(SPREAD_HTML, 0, 90) == (5 + 48 + 11, 5 + 50 + 9, 2)
    assert teamrankings.parse_spread_history(SPREAD_HTML, 3, 7) == (48, 50, 2)


TRENDS_HTML = """<table><tr><th>Team</th></tr>
<tr><td><a href="/ncaa-basketball/team/kansas">Kansas</a></td><td>21-14-0</td><td>60%</td><td>5</td><td>1</td></tr>
<tr><td>Kansas St</td><td>10-12-1</td><td>45%</td><td>-1</td><td>-1</td></tr></table>"""


def test_trends():
    assert teamrankings.parse_trends(TRENDS_HTML) == (31, 26, 1)
    assert teamrankings.parse_trends(TRENDS_HTML, "Kansas St") == (10, 12, 1)
    assert teamrankings.teamrankings_name("Kansas St.") == "Kansas St"


def test_teamrankings_urls():
    base = config.TEAMRANKINGS_URL
    assert teamrankings.spread_history_url("ncb", range(2026, 2027)) == \
        f"{base}/ncb/odds-history/results/?season-filter=2025"
    assert teamrankings.spread_history_url("ncb", range(2020, 2028)) == \
        f"{base}/ncb/odds-history/results/?season-filter=since_2019"
    assert teamrankings.trends_url("ncb", range(2026, 2027)).endswith("sc=is_fav&range=yearly_2025_2026")
    # A range starts at its first season, matching spread_history_url (the old code started a season late)
    assert teamrankings.trends_url("ncb", range(2020, 2028), "Kansas").endswith(
        "sc=all_games&range=yearly_since_2019_2020")
    assert teamrankings.trends_url("mlb", range(2024, 2025)).endswith("range=yearly_mlb_2024")
