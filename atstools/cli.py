"""Command line interface. Run with --help for usage."""
from __future__ import annotations

import argparse
import sys

from . import commands, config, report, web
from .models import spread_bounds


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atscbb",
        description="Compare KenPom, Torvik and Vegas college basketball spreads, today or historically.",
        epilog="Examples:  atscbb  |  atscbb 2/3/24  |  atscbb 2008-2026 --min-spread 3 --max-spread 7  |  "
               "atscbb --game 'Kansas St.' Kansas  |  atscbb --vegas 'since 2020' --team Kansas")
    parser.add_argument("target", nargs="?", default="today",
                        help="'today' (default), a date like 2/3/24 to scan, or a season/range like 2026, "
                             "2008-2026 or 'since 2015' to backtest")
    parser.add_argument("--game", nargs=2, metavar=("AWAY", "HOME"),
                        help="KenPom and Torvik spreads for one matchup")
    parser.add_argument("-n", "--neutral", action="store_true", help="with --game: neutral site")
    parser.add_argument("--year", type=int, default=config.CURRENT_SEASON,
                        help="with --game: season (default %(default)s)")
    parser.add_argument("--selftest", metavar="YEAR", type=int,
                        help="list team names from a past season that don't match current names")
    parser.add_argument("-q", "--quiet", action="store_true", help="scan without per-team ratings detail")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="backtest: list every game where the models pick different favorites")
    parser.add_argument("--min-spread", type=float, default=config.MIN_SPREAD,
                        help="smallest spread counted (default %(default)s)")
    parser.add_argument("--max-spread", type=float, default=config.MAX_SPREAD,
                        help="largest spread counted (default %(default)s)")
    parser.add_argument("--vegas", metavar="YEAR", help="Vegas point spread performance for a season or range")
    parser.add_argument("--team", metavar="TEAM", help="scan a team's games, or its ATS history with --vegas")
    return parser


def main(argv=None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        spread_bounds(args.min_spread, args.max_spread)  # Validate before doing any work
        if args.game:
            commands.matchup(args.game[0], args.game[1], args.neutral, args.year)
        elif args.selftest:
            commands.team_name_self_test(args.selftest)
        elif args.vegas:
            commands.vegas_history(args.vegas, args.team or "", args.min_spread, args.max_spread)
        elif args.team:
            commands.scan(args.team, not args.quiet)
        elif args.target.strip().lower() == "today" or "/" in args.target:
            commands.scan(args.target, not args.quiet)
        else:
            commands.backtest(args.target, args.min_spread, args.max_spread, show_disagreements=args.verbose)
            if "-" not in args.target and "since" not in args.target.lower():  # One season: add Vegas ATS
                commands.vegas_history(args.target, "", args.min_spread, args.max_spread)
    except ValueError as err:
        parser.exit(1, "\n%s\n" % err)
    except (web.FetchError, FileNotFoundError) as err:
        report.warn("\nERROR! %s" % err)
        sys.exit(2)
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
