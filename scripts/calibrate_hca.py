"""Re-check the three home court settings in atstools/config.py against the data now stored.

Not part of the package. Run from the project folder (uses cached data, downloading only what's stale):
    python scripts/calibrate_hca.py
    python scripts/calibrate_hca.py --first-season 2015

1. TORVIK_HCA: our Torvik formula vs Torvik's own published lines for this season's unplayed games.
2. DEFAULT_HCA: the best single flat KenPom home court vs actual final margins, by season.
3. BORROWED_HCA_MEAN: for past seasons that borrow the oldest stored KenPom home court table, the raw
   table vs a flat number vs the table shifted to an average.

KenPom ratings are end-of-season (or current), so the games being tested are already in the ratings.
That flattens every version a little; compare versions with each other, not against zero. Changing a
setting means re-recording the pinned totals in tests/test_regression.py.
"""
import argparse
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from atstools import config  # noqa: E402
from atstools.models import kenpom_spread, torvik_spread  # noqa: E402
from atstools.sources import hca, kenpom, torvik  # noqa: E402

RECENT_FULL_SEASONS = 5


def summary(errors):
    """(average miss, bias) where bias > 0 means home teams beat the prediction."""
    return st.mean(map(abs, errors)), st.mean(errors)


# ---------------------------------------------------------------- 1. Torvik home court vs Torvik's lines
def check_torvik(season):
    print("\n=== 1. TORVIK_HCA (now %.3f) vs Torvik's lines, %d unplayed games" % (config.TORVIK_HCA, season))
    ratings = torvik.ratings(season)
    games = [g for g in torvik.games(season) if not g.winner and g.home in ratings and g.away in ratings]
    if not games:
        print("No unplayed games with Torvik lines (season over?). Skipping.")
        return None

    def errors(subset, factor):
        out = []
        for g in subset:
            published = -g.torvik_spread if g.torvik_fav == g.home else g.torvik_spread   # Home perspective
            out.append(torvik_spread(g.home, g.away, ratings, g.neutral, factor) - published)
        return out

    neutral = [g for g in games if g.neutral]
    home = [g for g in games if not g.neutral]
    if neutral:
        mae, bias = summary(errors(neutral, 0))
        print("Neutral sites (no home court, checks the formula itself): n=%d  avg miss %.2f  bias %+.2f"
              % (len(neutral), mae, bias))
    if not home:
        return None
    print("Home games: n=%d" % len(home))
    print("  factor  avg miss  bias (+ = we favor home more than Torvik)")
    results = []
    for step in range(6, 19):
        factor = step / 1000
        mae, bias = summary(errors(home, factor))
        results.append((mae, factor))
        mark = "  <- current" if abs(factor - config.TORVIK_HCA) < 1e-9 else ""
        print("  %.3f   %.3f    %+.2f%s" % (factor, mae, -bias, mark))
    best = min(results)[1]
    print("Best fit: %.3f" % best)
    return best


# ---------------------------------------------------------------- 2 and 3. KenPom home court vs actual margins
def kenpom_games(seasons):
    """season -> [(home team, KenPom neutral-site home margin, actual home margin)] for played home games."""
    out = {}
    for season in seasons:
        ratings = kenpom.ratings(season)
        rows = []
        for g in torvik.games(season):
            if g.neutral or not g.winner or g.home not in ratings or g.away not in ratings:
                continue
            predicted = -kenpom_spread(g.home, g.away, ratings, {}, neutral=True)
            actual = g.margin if g.winner == g.home else -g.margin
            rows.append((g.home, predicted, actual))
        out[season] = rows
    return out


def check_flat(games):
    print("\n=== 2. DEFAULT_HCA (now %.1f): best flat KenPom home court vs actual margins" % config.DEFAULT_HCA)
    print("  season   games   best flat")
    for season, rows in games.items():
        partial = "  (in progress)" if season >= config.CURRENT_SEASON else ""
        print("  %d   %5d    %.2f%s" % (season, len(rows), st.mean(a - p for _, p, a in rows), partial))
    full = [s for s in games if s < config.CURRENT_SEASON]
    recent = full[-RECENT_FULL_SEASONS:]
    recent_rows = [x for s in recent for x in games[s]]
    all_rows = [x for s in full for x in games[s]]
    recent_best = st.mean(a - p for _, p, a in recent_rows)
    print("All full seasons %d-%d: best flat %.2f (by squared error), %.2f (by average miss)"
          % (full[0], full[-1], st.mean(a - p for _, p, a in all_rows), st.median(a - p for _, p, a in all_rows)))
    print("Last %d full seasons %d-%d: best flat %.2f" % (len(recent), recent[0], recent[-1], recent_best))
    for flat in sorted({config.DEFAULT_HCA, round(recent_best, 1)}):
        mae, bias = summary([a - (p + flat) for _, p, a in recent_rows])
        print("  flat %.1f on %d-%d: avg miss %.3f  bias %+.2f" % (flat, recent[0], recent[-1], mae, bias))
    return round(recent_best, 1)


def check_borrowed(games):
    stored = hca.stored_seasons()
    table = hca.read(hca.path_for(stored[0]))
    raw_mean = st.mean(table.values())
    borrowing = [s for s in games if s < stored[0]]
    print("\n=== 3. BORROWED_HCA_MEAN (now %.1f): seasons before %d borrow the %d table (raw average %.2f)"
          % (config.BORROWED_HCA_MEAN, stored[0], stored[0], raw_mean))
    if not borrowing:
        print("No seasons borrow the table. Skipping.")
        return None

    def mae(rows, value):
        return st.mean(abs(a - (p + value(h))) for h, p, a in rows)

    def shift_to(target):
        return lambda h: table.get(h, raw_mean) - raw_mean + target

    rows = [x for s in borrowing for x in games[s]]
    best = min((mae(rows, shift_to(t / 10)), t / 10) for t in range(25, 46))[1]   # Shift targets 2.5 to 4.5
    targets = sorted({config.BORROWED_HCA_MEAN, best})
    print("  season   raw table   flat %.1f   " % config.DEFAULT_HCA + "   ".join("shift to %.1f" % t for t in targets))
    for season in borrowing:
        cells = [mae(games[season], lambda h: table.get(h, config.DEFAULT_HCA)),
                 mae(games[season], lambda h: config.DEFAULT_HCA)]
        cells += [mae(games[season], shift_to(t)) for t in targets]
        print("  %d     " % season + "      ".join("%.3f" % c for c in cells))
    print("  all      " + "      ".join("%.3f" % c for c in [
        mae(rows, lambda h: table.get(h, config.DEFAULT_HCA)), mae(rows, lambda h: config.DEFAULT_HCA)]
        + [mae(rows, shift_to(t)) for t in targets]))
    print("Best shift target over %d-%d (by average miss): %.1f" % (borrowing[0], borrowing[-1], best))
    return best


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--first-season", type=int, default=config.FIRST_TORVIK_SEASON,
                        help="first season for the KenPom checks (default %(default)s)")
    args = parser.parse_args()
    torvik_best = check_torvik(config.CURRENT_SEASON)
    games = kenpom_games(range(max(args.first_season, config.FIRST_TORVIK_SEASON), config.CURRENT_SEASON + 1))
    flat_best = check_flat(games)
    borrowed_best = check_borrowed(games)

    print("\n=== Summary (current -> suggested)")
    for name, now, best, fmt in (("TORVIK_HCA", config.TORVIK_HCA, torvik_best, "%.3f"),
                                 ("DEFAULT_HCA", config.DEFAULT_HCA, flat_best, "%.1f"),
                                 ("BORROWED_HCA_MEAN", config.BORROWED_HCA_MEAN, borrowed_best, "%.1f")):
        suggestion = "n/a" if best is None else fmt % best
        print("  %-18s %s -> %s%s" % (name, fmt % now, suggestion,
                                      "" if best is None or abs(best - now) < 1e-9 else "   (differs)"))


if __name__ == "__main__":
    main()
