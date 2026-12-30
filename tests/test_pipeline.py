from datetime import date

from tally import notify, pipeline, rates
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


RATES = {"CHF": 0.93, "GBP": 0.85, "SEK": 11.0}
GOOD_BREAD = "date,item,qty,total\n2026-12-12,Rye,1,4.20\n2026-12-12,Bun,4,6.00\n"
GOOD_HONEY = "Datum;Was;Stück;Betrag\n12.12.2026;Waldhonig;1;9,30\n"


def test_report_names_each_stall_with_unreadable_rows(tmp_path, stalls, write, monkeypatch):
    # bread has bad rows in two files, wool in one; honey and pottery have none
    write("inbox/bread/a.csv", "date,item,qty,total\n2026-12-12,Rye,zwei,4.20\n")
    write("inbox/bread/b.csv", "date,item,qty,total\n2026-12-12,,1,4.20\n")
    write("inbox/honey/a.csv", GOOD_HONEY)
    write("inbox/wool/a.csv", "when\twhat\thow_many\tpaid\n12/12/26\tHat\t1\task\n")
    monkeypatch.setattr(rates, "fetch", lambda day, key, **kw: RATES)
    settings = load_settings(tmp_path, env={})
    in_file_order = list(stalls.values())

    for order, names in [
        (in_file_order, ["- Crumbwell Bakes: 2 rows", "- Woolridge Yarn & Socks: 1 row"]),
        (in_file_order[::-1], ["- Woolridge Yarn & Socks: 1 row", "- Crumbwell Bakes: 2 rows"]),
    ]:
        text = pipeline.run(settings, order, DAY, send=False).report_path.read_text()

        below = text.split("3 rows could not be read, see rejects.csv.\n")[1]
        assert [line for line in below.splitlines() if line] == names


def test_report_without_unreadable_rows_ends_as_before(tmp_path, stalls, write, monkeypatch):
    write("inbox/bread/a.csv", GOOD_BREAD)
    write("inbox/honey/a.csv", GOOD_HONEY)
    monkeypatch.setattr(rates, "fetch", lambda day, key, **kw: RATES)
    settings = load_settings(tmp_path, env={})

    result = pipeline.run(settings, list(stalls.values()), DAY, send=False)

    text = result.report_path.read_text()
    assert "could not be read" not in text
    assert text.endswith("- Rye (bread): 1 for 4.20\n")


def test_names_stay_out_of_message_and_csv_files(tmp_path, stalls, write, monkeypatch):
    write("inbox/bread/a.csv", GOOD_BREAD + "2026-12-12,,1,4.20\n")
    write("inbox/honey/a.csv", GOOD_HONEY)
    monkeypatch.setattr(rates, "fetch", lambda day, key, **kw: RATES)
    sent = []
    monkeypatch.setattr(notify, "send", lambda url, token, text: sent.append(text))
    settings = load_settings(tmp_path, env={})

    result = pipeline.run(settings, list(stalls.values()), DAY)

    assert sent == ["Tally 2026-12-12: 20.20 EUR today, 20.20 EUR this week.\n"
                    "Nothing from: Clayfoot Pots, Woolridge Yarn & Socks\n"
                    "Unreadable rows: 1"]
    assert (settings.reports / "rejects.csv").read_text() == (
        "stall,file,line,reason,row\n"
        'bread,a.csv,4,no item,"2026-12-12,,1,4.20"\n')
    assert result.report_path.with_suffix(".csv").read_text() == (
        "day,stall,eur\n2026-12-12,bread,10.20\n2026-12-12,honey,10.00\n")
