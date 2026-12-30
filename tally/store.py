"""The one table, in SQLite, plus the exchange rates we have already asked for."""

import csv
import sqlite3
from datetime import date, datetime, timezone

from .amounts import format_cents
from .readers import Sale

SCHEMA = """
CREATE TABLE IF NOT EXISTS sales (
    key          TEXT PRIMARY KEY,
    stall        TEXT NOT NULL,
    day          TEXT NOT NULL,
    item         TEXT NOT NULL,
    qty          INTEGER NOT NULL,
    amount_cents INTEGER NOT NULL,
    currency     TEXT NOT NULL,
    source       TEXT NOT NULL,
    line         INTEGER NOT NULL,
    loaded_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sales_day ON sales (day, stall);
CREATE TABLE IF NOT EXISTS rates (
    day      TEXT NOT NULL,
    currency TEXT NOT NULL,
    per_eur  TEXT NOT NULL,
    PRIMARY KEY (day, currency)
);
"""

LEDGER_COLUMNS = ["day", "stall", "item", "qty", "amount", "currency",
                  "source", "line", "loaded_at"]


class Store:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def add(self, sales, now=None):
        """Insert sales we do not have yet. Returns how many were new."""
        stamp = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
        before = self.db.total_changes
        with self.db:
            self.db.executemany(
                "INSERT OR IGNORE INTO sales VALUES (?,?,?,?,?,?,?,?,?,?)",
                [(s.key, s.stall, s.day.isoformat(), s.item, s.qty,
                  s.amount_cents, s.currency, s.source, s.line, stamp)
                 for s in sales],
            )
        return self.db.total_changes - before

    def between(self, first, last):
        rows = self.db.execute(
            "SELECT * FROM sales WHERE day BETWEEN ? AND ? "
            "ORDER BY day, stall, source, line",
            (first.isoformat(), last.isoformat()),
        )
        return [
            Sale(key=r["key"], stall=r["stall"], day=date.fromisoformat(r["day"]),
                 item=r["item"], qty=r["qty"], amount_cents=r["amount_cents"],
                 currency=r["currency"], source=r["source"], line=r["line"])
            for r in rows
        ]

    def missing_rates(self):
        """(day, currency) pairs that sales need and we have not fetched."""
        rows = self.db.execute(
            "SELECT DISTINCT s.day, s.currency FROM sales s "
            "LEFT JOIN rates r ON r.day = s.day AND r.currency = s.currency "
            "WHERE s.currency != 'EUR' AND r.day IS NULL ORDER BY 1, 2"
        )
        return [(date.fromisoformat(r[0]), r[1]) for r in rows]

    def save_rates(self, day, rates):
        with self.db:
            self.db.executemany(
                "INSERT OR REPLACE INTO rates VALUES (?,?,?)",
                [(day.isoformat(), cur, str(value)) for cur, value in rates.items()],
            )

    def rate(self, day, currency):
        if currency == "EUR":
            return "1"
        row = self.db.execute(
            "SELECT per_eur FROM rates WHERE day = ? AND currency = ?",
            (day.isoformat(), currency),
        ).fetchone()
        return row["per_eur"] if row else None

    def export_ledger(self, path):
        """The whole table as CSV, so it can be read without sqlite."""
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = self.db.execute("SELECT * FROM sales ORDER BY day, stall, source, line")
        with open(path, "w", newline="", encoding="utf-8") as fh:
            out = csv.writer(fh, lineterminator="\n")
            out.writerow(LEDGER_COLUMNS)
            for r in rows:
                out.writerow([r["day"], r["stall"], r["item"], r["qty"],
                              format_cents(r["amount_cents"]), r["currency"],
                              r["source"], r["line"], r["loaded_at"]])
