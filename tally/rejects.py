"""Rows nobody could read, written out so they can be sent back."""

import csv

COLUMNS = ["stall", "file", "line", "reason", "row"]


def write(path, rejects):
    """Rewritten on every run: fixing the row at the source clears it here."""
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(rejects, key=lambda r: (r.stall, r.source, r.line))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        out = csv.writer(fh, lineterminator="\n")
        out.writerow(COLUMNS)
        for r in ordered:
            out.writerow([r.stall, r.source, r.line, r.reason, r.raw])
    return len(ordered)
