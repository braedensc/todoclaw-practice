"""The weekly report, as Markdown to read and CSV to paste into a sheet."""

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import timedelta

from .amounts import convert, format_cents
from .dates import week_label, week_of

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


@dataclass
class StallWeek:
    slug: str
    name: str
    days: dict  # date -> euro cents
    lines: int = 0
    pieces: int = 0
    own_cents: int = 0
    currency: str = "EUR"

    @property
    def eur_cents(self):
        return sum(self.days.values())


def summarise(store, stalls, day):
    first, last = week_of(day)
    weeks = {s.slug: StallWeek(s.slug, s.name, defaultdict(int), currency=s.currency)
             for s in stalls}
    items = defaultdict(lambda: [0, 0])
    for sale in store.between(first, min(day, last)):
        week = weeks.get(sale.stall)
        if week is None:
            continue
        rate = store.rate(sale.day, sale.currency)
        eur = convert(sale.amount_cents, rate)
        week.days[sale.day] += eur
        week.lines += 1
        week.pieces += sale.qty
        week.own_cents += sale.amount_cents
        entry = items[(sale.stall, sale.item)]
        entry[0] += sale.qty
        entry[1] += eur
    return list(weeks.values()), items


def top_items(items, count=5):
    ranked = sorted(items.items(), key=lambda kv: (-kv[1][1], kv[0]))
    return ranked[:count]


def _rows(count):
    return f"{count} {'row' if count == 1 else 'rows'}"


def markdown(weeks, items, day, rejects=()):
    first, _ = week_of(day)
    dates = [first + timedelta(days=n) for n in range((day - first).days + 1)]
    out = [f"# Week {week_label(day)}", "",
           f"{first.isoformat()} to {day.isoformat()}, all in euro unless said.", ""]

    head = ["Stall"] + [DAY_NAMES[d.weekday()] for d in dates] + ["Week"]
    out.append("| " + " | ".join(head) + " |")
    out.append("|" + "---|" + "--:|" * (len(head) - 1))
    for w in weeks:
        cells = [format_cents(w.days[d]) if d in w.days else "–" for d in dates]
        out.append("| " + " | ".join([w.name, *cells, format_cents(w.eur_cents)]) + " |")
    totals = [format_cents(sum(w.days.get(d, 0) for w in weeks)) for d in dates]
    grand = format_cents(sum(w.eur_cents for w in weeks))
    out.append("| " + " | ".join(["**All**", *totals, f"**{grand}**"]) + " |")

    out += ["", "## Per stall", ""]
    for w in weeks:
        if not w.lines:
            out.append(f"- {w.name}: nothing this week")
            continue
        text = f"- {w.name}: {w.lines} sales, {w.pieces} pieces"
        if w.currency != "EUR":
            text += f", {format_cents(w.own_cents)} {w.currency}"
        out.append(text)

    best = top_items(items)
    if best:
        out += ["", "## Sold best", ""]
        for (stall, item), (qty, eur) in best:
            out.append(f"- {item} ({stall}): {qty} for {format_cents(eur)}")

    if rejects:
        out += ["", f"{_rows(len(rejects))} could not be read, see rejects.csv.", ""]
        per_stall = Counter(r.stall for r in rejects)
        out += [f"- {w.name}: {_rows(per_stall[w.slug])}"
                for w in weeks if per_stall[w.slug]]
    return "\n".join(out) + "\n"


def write(folder, store, stalls, day, rejects=()):
    folder.mkdir(parents=True, exist_ok=True)
    weeks, items = summarise(store, stalls, day)
    label = week_label(day)
    md_path = folder / f"{label}.md"
    md_path.write_text(markdown(weeks, items, day, rejects), encoding="utf-8")
    with open(folder / f"{label}.csv", "w", newline="", encoding="utf-8") as fh:
        out = csv.writer(fh, lineterminator="\n")
        out.writerow(["day", "stall", "eur"])
        for w in weeks:
            for d in sorted(w.days):
                out.writerow([d.isoformat(), w.slug, format_cents(w.days[d])])
    return md_path, weeks
