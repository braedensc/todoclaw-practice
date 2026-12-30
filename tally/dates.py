"""Dates and weeks."""

from datetime import date, datetime, timedelta

# strptime's %b depends on the locale, so month names are swapped for numbers.
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun",
           "jul", "aug", "sep", "oct", "nov", "dec"]


class BadDate(ValueError):
    pass


def parse_day(text, fmt):
    text = (text or "").strip()
    if not text:
        raise BadDate("no date")
    if "%b" in fmt:
        lowered = text.lower()
        for number, name in enumerate(_MONTHS, start=1):
            if name in lowered:
                text = lowered.replace(name, f"{number:02d}", 1)
                fmt = fmt.replace("%b", "%m")
                break
    try:
        return datetime.strptime(text, fmt).date()
    except ValueError:
        raise BadDate(f"not a date: {text!r}")


def week_of(day):
    """(monday, sunday) of the ISO week the day is in."""
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


def week_label(day):
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def yesterday(today=None):
    return (today or date.today()) - timedelta(days=1)
