"""Tell the group chat that the numbers are in."""

import logging

import requests

from .amounts import format_cents

log = logging.getLogger(__name__)


def message(day, weeks, reject_count):
    total = sum(w.eur_cents for w in weeks)
    today = sum(w.days.get(day, 0) for w in weeks)
    lines = [f"Tally {day.isoformat()}: {format_cents(today)} EUR today, "
             f"{format_cents(total)} EUR this week."]
    silent = [w.name for w in weeks if day not in w.days]
    if silent:
        lines.append("Nothing from: " + ", ".join(silent))
    if reject_count:
        lines.append(f"Unreadable rows: {reject_count}")
    return "\n".join(lines)


def send(url, token, text, session=None):
    """A failed message should not fail the night's run."""
    if not url:
        log.info("TALLY_NOTIFY_URL not set, not sending a message")
        return False
    session = session or requests.Session()
    try:
        resp = session.post(url, json={"text": text},
                            headers={"Authorization": f"Bearer {token}"}, timeout=10)
        resp.raise_for_status()
    except requests.RequestException as exc:
        log.warning("could not send the message: %s", exc)
        return False
    return True
