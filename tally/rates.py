"""Daily exchange rates from Kurswaage.

One call per day gives every currency against the euro. On weekends and
holidays they answer with the last working day's figures, which is fine.
"""

import logging
import os
import time

import requests

# TALLY_RATES_URL points somewhere else when we try things out (tools/try/).
API_URL = "https://api.kurswaage.example/v1/daily"
TIMEOUT = 15

log = logging.getLogger(__name__)


class RatesError(Exception):
    pass


def fetch(day, key, session=None, pause=2.0, attempts=3):
    """Return {"CHF": 0.93, ...} for the day."""
    if not key:
        raise RatesError("TALLY_RATES_KEY is not set")
    session = session or requests.Session()
    last = None
    for attempt in range(1, attempts + 1):
        try:
            resp = session.get(
                os.environ.get("TALLY_RATES_URL") or API_URL,
                params={"date": day.isoformat(), "base": "EUR"},
                headers={"X-Api-Key": key},
                timeout=TIMEOUT,
            )
        except requests.RequestException as exc:
            last = str(exc)
        else:
            if resp.status_code in (401, 403):
                raise RatesError("the rates service rejected the key")
            if resp.status_code == 200:
                return _rates_from(resp)
            last = f"HTTP {resp.status_code}"
            if resp.status_code < 500 and resp.status_code != 429:
                break
        log.warning("rates for %s: %s (try %d)", day, last, attempt)
        if attempt < attempts:
            time.sleep(pause * attempt)
    raise RatesError(f"no rates for {day}: {last}")


def _rates_from(resp):
    try:
        body = resp.json()
        rates = body["rates"]
        clean = {cur: float(value) for cur, value in rates.items()}
    except (ValueError, KeyError, TypeError, AttributeError):
        raise RatesError("the rates service sent something unreadable")
    if any(value <= 0 for value in clean.values()):
        raise RatesError("the rates service sent a rate of zero or less")
    return clean


def fill_missing(store, key, needed=("CHF", "GBP", "SEK"), **kwargs):
    """Ask for every day that has sales without a rate."""
    missing = store.missing_rates()
    days = sorted({day for day, _ in missing})
    for day in days:
        rates = fetch(day, key, **kwargs)
        wanted = set(needed) | {cur for d, cur in missing if d == day}
        absent = sorted(wanted - set(rates))
        if any((day, cur) in missing for cur in absent):
            raise RatesError(f"no rate for {', '.join(absent)} on {day}")
        store.save_rates(day, {c: v for c, v in rates.items() if c in wanted})
    return len(days)
