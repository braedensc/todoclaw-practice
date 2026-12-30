# tally

Adds up what the four of us sell at the Saturday-and-weekday market, so that I
(Hetty) do not have to do it with a calculator on Sunday night any more.

Everybody keeps their own kind of file and nobody is going to change, so tally
reads all four:

| stall | who | money | how the file looks |
|---|---|---|---|
| bread | Bruno | EUR | comma separated, ISO dates |
| honey | me | CHF | semicolons, `12,50`, `dd.mm.yyyy` |
| pottery | Pia | GBP | price is for **one** piece, `Dec 12 2026` |
| wool | Sal | SEK | tabs, `dd/mm/yy` |

The details are in `stalls.toml`, and there is more about each in
[docs/stalls.md](docs/stalls.md).

## What it does every night

1. reads every `.csv` under `inbox/<stall>/`
2. puts the sales into `data/tally.db` (and a readable copy, `data/ledger.csv`)
3. writes the rows it could not understand to `reports/rejects.csv`
4. fetches the exchange rates from Kurswaage for any day it has no rate for
5. writes `reports/<year>-W<week>.md` and `.csv`
6. posts two lines into our group chat

Running it again is fine, rows are not counted twice.

GitHub Actions does this at 01:30 UTC (`.github/workflows/nightly.yml`) and
commits `data/` and `reports/` back.

## What it needs

- Python 3.12 or newer, `pip install -r requirements.txt`
- `TALLY_RATES_KEY` - our key for Kurswaage
- `TALLY_NOTIFY_URL` and `TALLY_NOTIFY_TOKEN` - the webhook of the group chat.
  Without the URL it just does not post.

## By hand

    python -m tally run                     # yesterday
    python -m tally run --date 2026-12-12
    python -m tally run --no-notify
    python -m tally check                   # which rows are broken?
    python -m tally report --date 2026-12-12

Tests: `python -m pytest`.

## Things that catch people out

- A date after the market day is taken for a typo and lands in the rejects.
- Total lines at the bottom of a file (`Total`, `Summe`) are skipped.
- `report` does not know about rejects, only `run` does.
