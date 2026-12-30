"""Money as the stallholders type it, turned into whole cents."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

# Things people put around a number.
_NOISE = re.compile(r"(chf|gbp|sek|eur|fr\.|kr|£|€|\.-|,-|:-)", re.IGNORECASE)


class BadAmount(ValueError):
    pass


def parse_cents(text, decimal="."):
    """'£14.00' -> 1400, "1'250,50" -> 125050 (with decimal=',')."""
    if text is None:
        raise BadAmount("no amount")
    cleaned = _NOISE.sub("", text)
    cleaned = cleaned.replace("\u00a0", "").replace(" ", "").replace("'", "")
    if not cleaned:
        raise BadAmount("no amount")

    thousands = "." if decimal == "," else ","
    cleaned = cleaned.replace(thousands, "")
    if decimal != ".":
        cleaned = cleaned.replace(decimal, ".")

    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise BadAmount(f"not an amount: {text!r}")
    if not value.is_finite():
        raise BadAmount(f"not an amount: {text!r}")
    return int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def parse_qty(text):
    text = (text or "").strip()
    if not text:
        return 1
    if text.lower().endswith("x"):
        text = text[:-1].strip()
    if not re.fullmatch(r"-?\d+", text):
        raise BadAmount(f"not a count: {text!r}")
    qty = int(text)
    if qty == 0:
        raise BadAmount("count is zero")
    return qty


def format_cents(cents):
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    return f"{sign}{whole}.{part:02d}"


def convert(cents, per_eur):
    """Convert cents of a foreign currency to euro cents.

    per_eur is how much of that currency one euro buys.
    """
    value = Decimal(cents) / Decimal(str(per_eur))
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
