"""python -m tally <command>"""

import argparse
import logging
import sys
from datetime import date

from . import pipeline, report
from .config import ConfigError, load_settings, load_stalls
from .dates import yesterday
from .rates import RatesError
from .store import Store


def _day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"want YYYY-MM-DD, got {text!r}")


def build_parser():
    parser = argparse.ArgumentParser(prog="tally", description="Stall bookkeeping.")
    parser.add_argument("--root", default=".", help="folder with inbox/ and stalls.toml")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="the nightly run")
    run.add_argument("--date", type=_day, help="market day (default: yesterday)")
    run.add_argument("--no-notify", action="store_true")

    rep = sub.add_parser("report", help="write a week's report again")
    rep.add_argument("--date", type=_day, help="any day; the report stops there")

    check = sub.add_parser("check", help="read the inbox and list unreadable rows")
    check.add_argument("--date", type=_day)
    return parser


def cmd_check(settings, stalls, day):
    from .readers import read_file, stall_files

    bad = 0
    for stall in stalls:
        for path in stall_files(settings.inbox, stall):
            result = read_file(path, stall, latest_day=day)
            print(f"{stall.slug}/{path.name}: {len(result.sales)} ok, "
                  f"{len(result.rejects)} bad")
            for r in result.rejects:
                print(f"    line {r.line}: {r.reason}")
            bad += len(result.rejects)
    return 1 if bad else 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = load_settings(args.root)
    day = args.date or yesterday()
    try:
        stalls = load_stalls(settings.root / "stalls.toml")
        if args.command == "check":
            return cmd_check(settings, stalls, day)
        if args.command == "report":
            store = Store(settings.database)
            try:
                path, _ = report.write(settings.reports, store, stalls, day, 0)
            finally:
                store.close()
            print(path)
            return 0
        summary = pipeline.run(settings, stalls, day, send=not args.no_notify)
    except (ConfigError, RatesError) as exc:
        print(f"tally: {exc}", file=sys.stderr)
        return 2
    print(f"{summary.new_rows} new rows, {summary.rejected} rejected, "
          f"report in {summary.report_path}")
    return 0
