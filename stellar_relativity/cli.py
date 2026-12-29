"""Command-line interface for stellar-relativity.

    stellar-relativity list
    stellar-relativity report "Proxima Centauri" --speed 0.9
    stellar-relativity table --speed 0.5
    stellar-relativity rocket "Sirius A" --g 1.0
    stellar-relativity roundtrip "Proxima Centauri" --speed 0.9 --stay 2
    stellar-relativity map
    stellar-relativity export --speed 0.9 > catalog.json
"""

from __future__ import annotations

import argparse
import sys

from .catalog import load_catalog
from .compare import comparison_table
from .exporter import export_json
from .relativistic_rocket import flip_and_burn
from .report import DEFAULT_OBSERVATION_YEAR, report
from .roundtrip import coast_profile, format_roundtrip, rocket_profile, roundtrip
from .starmap import ascii_sky


def _add_speed(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--speed",
        type=float,
        default=0.9,
        metavar="BETA",
        help="cruise speed as a fraction of light speed (0 < beta < 1); default 0.9",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stellar-relativity",
        description="How the nearest stars relate to Earth through special relativity.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list every star in the catalog")

    p_report = sub.add_parser("report", help="full relativity report for one star")
    p_report.add_argument("star", help="star name, e.g. 'Proxima Centauri'")
    _add_speed(p_report)
    p_report.add_argument(
        "--year", type=int, default=DEFAULT_OBSERVATION_YEAR,
        help=f"observation year (default {DEFAULT_OBSERVATION_YEAR})",
    )

    p_table = sub.add_parser("table", help="comparison table across all stars")
    _add_speed(p_table)

    p_rocket = sub.add_parser("rocket", help="constant-g flip-and-burn trip to a star")
    p_rocket.add_argument("star", help="star name, e.g. 'Sirius A'")
    p_rocket.add_argument(
        "--g", type=float, default=1.0, metavar="GFORCE",
        help="proper acceleration in multiples of Earth gravity (default 1.0)",
    )

    p_round = sub.add_parser(
        "roundtrip",
        help="twin-paradox round trip to a star and back",
    )
    p_round.add_argument("star", help="star name, e.g. 'Proxima Centauri'")
    p_round.add_argument(
        "--speed",
        type=float,
        default=None,
        metavar="BETA",
        help="coast speed as a fraction of light speed for both legs (default 0.9)",
    )
    p_round.add_argument(
        "--g",
        type=float,
        default=None,
        metavar="GFORCE",
        help="flip-and-burn proper acceleration in g for both legs",
    )
    p_round.add_argument(
        "--stay",
        type=float,
        default=0.0,
        metavar="YEARS",
        help="years spent at rest at the star (default 0)",
    )
    p_round.add_argument(
        "--year",
        type=int,
        default=DEFAULT_OBSERVATION_YEAR,
        help=f"departure year (default {DEFAULT_OBSERVATION_YEAR})",
    )
    p_round.add_argument(
        "--outbound-speed", type=float, default=None, metavar="BETA",
        help="coast speed for the outbound leg only",
    )
    p_round.add_argument(
        "--inbound-speed", type=float, default=None, metavar="BETA",
        help="coast speed for the inbound leg only",
    )
    p_round.add_argument(
        "--outbound-g", type=float, default=None, metavar="GFORCE",
        help="flip-and-burn g for the outbound leg only",
    )
    p_round.add_argument(
        "--inbound-g", type=float, default=None, metavar="GFORCE",
        help="flip-and-burn g for the inbound leg only",
    )

    sub.add_parser("map", help="ASCII sky map of the catalog")

    p_export = sub.add_parser("export", help="emit the full catalog as JSON")
    _add_speed(p_export)

    return parser


def _roundtrip_leg(speed, g_force, default_speed, default_g):
    if speed is not None and g_force is not None:
        raise ValueError("choose either a coast --speed or a rocket --g for each leg")
    if g_force is not None:
        return rocket_profile(g_force)
    if speed is not None:
        return coast_profile(speed)
    if default_g is not None:
        return rocket_profile(default_g)
    beta = 0.9 if default_speed is None else default_speed
    return coast_profile(beta)


def _roundtrip_profiles(args):
    if args.speed is not None and args.g is not None:
        raise ValueError(
            "choose either --speed (coast) or --g (flip-and-burn), not both"
        )
    outbound = _roundtrip_leg(
        args.outbound_speed, args.outbound_g, args.speed, args.g
    )
    inbound = _roundtrip_leg(
        args.inbound_speed, args.inbound_g, args.speed, args.g
    )
    return outbound, inbound


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "list":
        for star in load_catalog():
            print(f"{star.name:22} {star.distance_ly:>8.3f} ly  {star.spectral_type}")
        return 0

    if args.command == "report":
        try:
            print(report(args.star, beta=args.speed, observation_year=args.year))
        except KeyError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        return 0

    if args.command == "table":
        print(comparison_table(beta=args.speed))
        return 0

    if args.command == "rocket":
        from .catalog import find

        try:
            star = find(args.star)
        except KeyError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        try:
            trip = flip_and_burn(star.distance_ly, g_force=args.g)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(f"{star.name}: flip-and-burn at {args.g:g} g over {star.distance_ly:.3g} ly")
        print(f"  ship time   : {trip.ship_time_years:.2f} years")
        print(f"  Earth time  : {trip.earth_time_years:.2f} years")
        print(f"  peak speed  : {trip.peak_beta:.4f} c  (gamma {trip.peak_gamma:.3f})")
        return 0

    if args.command == "roundtrip":
        try:
            outbound, inbound = _roundtrip_profiles(args)
            result = roundtrip(
                args.star,
                outbound=outbound,
                inbound=inbound,
                stay_years=args.stay,
                departure_year=args.year,
            )
        except KeyError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(format_roundtrip(result))
        return 0

    if args.command == "map":
        print(ascii_sky())
        return 0

    if args.command == "export":
        print(export_json(beta=args.speed))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
