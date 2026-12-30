# The nightly run, on a made-up market

Set up with `sh tools/try/set-up.sh`, and keep `.venv/bin/python tools/try/services.py` running (it plays the rates service and the group chat). `sh tools/try/fresh.sh` starts over. Go through the steps in this order, from a fresh start. "W50.md" is `tools/try/work/reports/2026-W50.md`.

1. Run `sh tools/try/tally.sh check --date 2026-12-12`. Comes back: ends with 1; card 4 ok 1 bad (line 6), cash 10 ok 2 bad (lines 12, 13), honey 5 ok 2 bad (lines 7, 8), pottery 4 ok 2 bad (lines 6, 7), wool 5 ok 1 bad (line 7).
2. Run `sh tools/try/tally.sh run --date 2026-12-12`. Comes back: ends with 0; bread 14, honey 5, pottery 4, wool 5 new rows; "28 new rows, 8 rejected".
3. Read W50.md. Comes back: week totals Crumbwell 1402.35, Honeycombe 1457.22, Clayfoot 171.03, Woolridge 71.65; per day Mon 84.75, Wed 47.27, Fri 14.70, Sat 2955.53, all 3102.25.
4. In W50.md, "Per stall" and "Sold best". Comes back: 12 sales/42 pieces, 5/15 (1342.50 CHF), 4/12 (144.50 GBP), 5/9 (802.50 SEK); best is Geschenkkorb 5 for 1359.24, then Wedding order 1250.50, Sourdough 15 for 73.50, Waldhonig 5 for 63.20, the serving bowl 1 for 56.47; last line "8 rows could not be read". Below that line, in this order: Crumbwell 3 rows, Honeycombe 2, Clayfoot 2, Woolridge 1.
5. Read `tools/try/work/reports/rejects.csv`. Comes back: 8 rows, each with stall, file, line, reason and the row as typed: no item, count is zero, date in the future (bread 13, pottery 7), not a count 'zwei', not a date '31.11.2026', not an amount 'ask Pia', no amount (Mittens).
6. Read `tools/try/work/data/ledger.csv`. Comes back: 28 rows; Jug has qty 2 and 44.00 GBP, Mug 3 and 28.50, the returned Socks -1 and -90.00 SEK, "Yarn, grön" 312.50, the Geschenkkorb 1250.50 CHF; names keep their letters.
7. Read `tools/try/work/chat.txt` and `rates.txt`. Comes back: one message, "Tally 2026-12-12: 2955.53 EUR today, 3102.25 EUR this week." and "Unreadable rows: 8"; rates asked for 12-07, 12-09 and 12-12, once each.
8. Do step 2 again. Comes back: "0 new rows, 8 rejected", W50.md as before, the same message a second time in chat.txt, no new line in rates.txt.
9. `cp tools/try/later/bread-late.csv tools/try/work/inbox/bread/` and `cp tools/try/later/pottery-no-count.csv tools/try/work/inbox/pottery/`, then run step 2 with `--no-notify`. Comes back: "2 new rows, 9 rejected" (one for "missing column(s): Count"), W50.md all 3121.45, chat.txt unchanged. Below "9 rows could not be read" in W50.md, Clayfoot has 3 rows.
10. Run `sh tools/try/tally.sh report --date 2026-12-09` and read W50.md. Comes back: columns Mon to Wed only, all 132.02.
11. `cp tools/try/later/bread-new-year.csv tools/try/work/inbox/bread/` and `cp tools/try/later/wool-new-year.csv tools/try/work/inbox/wool/`, then `sh tools/try/tally.sh run --date 2027-01-02`. Comes back: "6 new rows, 8 rejected", a report 2026-W53.md: Crumbwell 37.90, Woolridge 32.43, all 70.33, Honeycombe and Clayfoot "nothing this week".
12. Read the end of chat.txt. Comes back: "Tally 2027-01-02: 12.60 EUR today, 70.33 EUR this week.", "Nothing from: Honeycombe Imkerei, Clayfoot Pots, Woolridge Yarn & Socks", "Unreadable rows: 8".
13. Run `sh tools/try/fresh.sh`, then `TRY_RATES_KEY=wrong sh tools/try/tally.sh run --date 2026-12-12`. Comes back: ends with 2 and "tally: the rates service rejected the key"; no 2026-W50.md and no chat.txt.
14. Run `sh tools/try/tally.sh --root /nonexistent check`. Comes back: ends with 2, "tally: no stall file at /nonexistent/stalls.toml".

May differ each time: the `loaded_at` column of ledger.csv.
