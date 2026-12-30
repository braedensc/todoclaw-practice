"""Read a stall's CSV files into sales, keeping the broken rows aside."""

import csv
import hashlib
from dataclasses import dataclass, field
from datetime import date

from .amounts import BadAmount, parse_cents, parse_qty
from .dates import BadDate, parse_day


@dataclass(frozen=True)
class Sale:
    key: str
    stall: str
    day: date
    item: str
    qty: int
    amount_cents: int
    currency: str
    source: str
    line: int


@dataclass(frozen=True)
class Reject:
    stall: str
    source: str
    line: int
    reason: str
    raw: str


@dataclass
class FileResult:
    source: str
    sales: list = field(default_factory=list)
    rejects: list = field(default_factory=list)


def row_key(stall, source, line):
    text = f"{stall}|{source}|{line}"
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def stall_files(inbox, stall):
    folder = inbox / stall.slug
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir()
                  if p.suffix.lower() == ".csv" and not p.name.startswith("."))


def read_file(path, stall, latest_day):
    """Parse one file. latest_day: anything dated after it is a typo."""
    result = FileResult(source=path.name)

    def reject(line, reason, raw=""):
        result.rejects.append(Reject(stall.slug, path.name, line, reason, raw))

    try:
        text = path.read_text(encoding=stall.encoding)
    except UnicodeDecodeError:
        reject(0, f"file is not {stall.encoding}")
        return result

    lines = text.splitlines()
    reader = csv.DictReader(lines, delimiter=stall.delimiter)
    header = [h.strip() for h in (reader.fieldnames or [])]
    reader.fieldnames = header
    wanted = [stall.date_column, stall.item_column,
              stall.qty_column, stall.amount_column]
    missing = [c for c in wanted if c not in header]
    if missing:
        reject(1, "missing column(s): " + ", ".join(missing),
               lines[0] if lines else "")
        return result

    for row in reader:
        line = reader.line_num
        raw = lines[line - 1]
        values = [(row.get(c) or "").strip() for c in wanted]
        if not any(values):
            continue
        day_text, item, qty_text, amount_text = values
        if item.lower() in ("total", "summe", "sum"):
            continue
        try:
            day = parse_day(day_text, stall.date_format)
            qty = parse_qty(qty_text)
            cents = parse_cents(amount_text, stall.decimal)
        except (BadDate, BadAmount) as exc:
            reject(line, str(exc), raw)
            continue
        if not item:
            reject(line, "no item", raw)
            continue
        if day > latest_day:
            reject(line, f"date is in the future: {day.isoformat()}", raw)
            continue
        if stall.amount_is == "unit":
            cents *= qty
        elif qty < 0 and cents > 0:
            # a return written as -1 with the price left positive
            cents = -cents
        result.sales.append(Sale(
            key=row_key(stall.slug, path.name, line),
            stall=stall.slug,
            day=day,
            item=item,
            qty=qty,
            amount_cents=cents,
            currency=stall.currency,
            source=path.name,
            line=line,
        ))
    return result
