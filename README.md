# CBB-Tools
College basketball analytics tools for fun analysis, and maybe betting insights if we're lucky.

This tool compares Ken Pomeroy's and Bart Torvik's college basketball power ratings with each other and with the Las Vegas point spread, for today's games or historically. Data is downloaded at most once per cache period and stored under `local/`, so heavy iteration doesn't hammer the source sites. Historical Vegas spread data does fetch from the internet on every run. Be a good internet citizen for all use cases.

## Setup
```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```
This installs two commands, `atscbb` (command line) and `atscbb-gui`. `python atscbb.py` and `python atscbb_GUI.py` still work from the project folder, and so does `python -m atstools`.

**KenPom credentials** (optional, for live home court advantage): A subscription is required for authentication.  Set `KENPOM_EMAIL` and `KENPOM_PASSWORD`, or create `secure/creds.txt` with the email on line 1 and the password on line 2 (`chmod 600 secure/creds.txt`). Without them, the last stored home court data is used, this is fine mostly without a subscription as it changes more slowly than GitHub typically updates.

## Usage
| Command | What it does |
|---|---|
| `atscbb` | Today's games: Torvik, KenPom and BetOnline spreads |
| `atscbb 2/3/24` | Any date's games (Vegas lines only exist for today) |
| `atscbb --team Kansas` | One team's games this season |
| `atscbb 2026` | Backtest both models for a season, plus Vegas favorites' ATS record |
| `atscbb 2008-2026 --min-spread 3 --max-spread 7` | Backtest a range within a spread window (`-v` lists every disagreement) |
| `atscbb --game "Kansas St." Kansas [-n] [--year 2015]` | KenPom and Torvik spreads for one matchup (`-n` neutral site) |
| `atscbb --vegas "since 2015"` | Vegas favorites' ATS record by spread window |
| `atscbb --vegas 2026 --team "Kansas"` | One team's ATS record |
| `atscbb --selftest 2008` | Team names from a past season that no longer match |

Seasons are named by the year they end (2027 is 2026-27). The current season is worked out from today's date; set `ATS_SEASON` to pin it. `NO_COLOR=1` turns off colored output in terminals.

## How It Works
| Module | Role |
|---|---|
| `atstools/config.py` | Seasons, paths, cache ages, URLs and limits: the only place these are set |
| `atstools/sources/` | One module per source (`torvik`, `kenpom`, `hca`, `vegas`, `teamrankings`): download and parse |
| `atstools/cache.py` | Local copies: refresh when stale, atomic writes, never overwrite good data with a failed download |
| `atstools/names.py` | Translating team names to KenPom's current names, as lookup tables |
| `atstools/models.py` | Data types and the spread math (no I/O, unit tested) |
| `atstools/analysis.py` | Scan, backtest, matchup, Vegas history: return result objects |
| `atstools/report.py` | All printing (color only on a terminal) |
| `atstools/commands.py` | Run an analysis and print it; shared by `cli.py` and `gui.py` |

**Models** KenPom's and Torvik's spread is `(home net − away net) × (home tempo + away tempo) / 200`, plus the home team's home court advantage (team-specific from KenPom; 3.3 for teams no longer in D1, +/- ~1.1% for Torvik). Backtests use each season's current (or final) ratings, not ratings as of game day, and KenPom's home court numbers have no history, so past seasons use the oldest stored copy, shifted so its average is 3.3 points (each team keeps its difference from average; this fit actual home margins better than either the raw copy or a flat 3.3). Error grows the further back you go.  Torvik spread is only calculated for specific, arbitrary game queries. For modes that use games on the actual schedule his spread number is directly from that (and slightly more accurate).

**Re-checking Home Court** The three home court settings in `config.py` (`TORVIK_HCA`, `DEFAULT_HCA`, `BORROWED_HCA_MEAN`) were fit to the data stored in December 2026. Run `python scripts/calibrate_hca.py` later in a season to see whether they are still the best fit; it prints each fit and a current -> suggested summary. Changing a setting means re-recording the pinned totals in `tests/test_regression.py`.

**Vegas History** Comes from teamrankings.com and is chronologically correct. TeamRankings supports
single seasons or "since season X" through today, so a range always runs to the current season. These functions technically work with other sports, but is most tested with college basketball within these tools.

**Team Names** KenPom is the common naming, and the source of truth for what a school is called when matching different datasets. Torvik and old KenPom names are translated with an exact lookup table; Vegas names, which vary day to day, use ordered partial matches. A scan reports any Vegas team it couldn't match, and `--selftest` finds renamed teams in older seasons.

## Tests
```bash
.venv/bin/python -m pytest
```
`tests/test_regression.py` checks backtest totals on the stored 2008-2026 data against numbers recorded from the original code before the refactor. This can be used to verify algorithm changes. Recorded numbers would need to change with Torvik or KenPom model changes.

## Sources
- https://barttorvik.com: game lists, e.g. https://barttorvik.com/2026_super_sked.csv
- https://kenpom.com: ratings from the front page; home court advantage through kenpompy (subscription)
- https://www.teamrankings.com: historical ATS results
- https://madduxsports.com: today's lines (BetOnline), https://madduxsports.com/college-basketball-lines.php
