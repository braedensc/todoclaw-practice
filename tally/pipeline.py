"""One night's run, start to finish."""

import logging
from dataclasses import dataclass

from . import notify, rates, rejects, report
from .readers import read_file, stall_files
from .store import Store

log = logging.getLogger(__name__)


@dataclass
class Summary:
    new_rows: int
    rejected: int
    report_path: object
    notified: bool


def load_inbox(store, settings, stalls, day):
    """Read every file in the inbox. Returns (new rows, rejects)."""
    new_rows = 0
    broken = []
    for stall in stalls:
        files = stall_files(settings.inbox, stall)
        added = 0
        for path in files:
            result = read_file(path, stall, latest_day=day)
            added += store.add(result.sales)
            broken.extend(result.rejects)
        log.info("%s: %d file(s), %d new rows", stall.slug, len(files), added)
        new_rows += added
    return new_rows, broken


def run(settings, stalls, day, send=True):
    store = Store(settings.database)
    try:
        new_rows, broken = load_inbox(store, settings, stalls, day)
        rejected = rejects.write(settings.reports / "rejects.csv", broken)
        rates.fill_missing(store, settings.rates_key)
        store.export_ledger(settings.data / "ledger.csv")
        path, weeks = report.write(settings.reports, store, stalls, day, rejected)
    finally:
        store.close()

    notified = False
    if send:
        text = notify.message(day, weeks, rejected)
        notified = notify.send(settings.notify_url, settings.notify_token, text)
    return Summary(new_rows, rejected, path, notified)
