# Notes on the files

How the files get here: each of us puts them into our folder under `inbox/`
with the GitHub web page ("Add file" → "Upload files"). The name does not
matter much as long as it ends in `.csv`; most of us use the date.

## bread (Bruno)

Two files on most days: the cash box (Bruno types it up, `2026-12-12-cash.csv`)
and the card reader's own export (`2026-12-12-card.csv`). Both have the same
columns. The card one has an extra `ref` column which we ignore.

    date,item,qty,total
    2026-12-12,Sourdough,2,9.80

## honey (Hetty)

Out of my spreadsheet. `Betrag` is what was paid, not the price of one jar.

    Datum;Was;Stück;Betrag
    12.12.2026;Waldhonig 500g;2;24,00

## pottery (Pia)

Pia's phone app. `Price` is the price of one piece and the app will not do
otherwise.

    Sold on,Description,Price,Count
    Dec 12 2026,Mug,£9.50,3

## wool (Sal)

Tab separated, pasted out of a notes app. Returns are written with `-1`.

    when	what	how_many	paid
    12/12/26	Socks	1	90 kr

## Adding a stall

A new table in `stalls.toml` and a folder in `inbox/`. If the new one takes a
currency we do not have yet, add it to `needed` in `tally/rates.py`.
