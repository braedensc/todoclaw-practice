from datetime import date

from tally import pipeline, rates
from tally.config import load_settings

DAY = date(2026, 12, 12)


def test_run_twice(tmp_path, stalls, write, monkeypatch):
    write("inbox/bread/2026-12-12.csv",
          "date,item,qty,total\n2026-12-12,Rye,1,4.20\n2026-12-12,Bun,4,6.00\n")
    write("inbox/honey/2026-12-12.csv",
          "Datum;Was;Stück;Betrag\n12.12.2026;Waldhonig;1;9,30\n")
    monkeypatch.setattr(rates, "fetch",
                        lambda day, key, **kw: {"CHF": 0.93, "GBP": 0.85, "SEK": 11.0})
    settings = load_settings(tmp_path, env={})

    first = pipeline.run(settings, list(stalls.values()), DAY, send=False)
    second = pipeline.run(settings, list(stalls.values()), DAY, send=False)

    assert (first.new_rows, second.new_rows) == (3, 0)
    text = first.report_path.read_text()
    assert "**20.20**" in text
    assert "Clayfoot Pots: nothing this week" in text
