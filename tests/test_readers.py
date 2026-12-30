from datetime import date

from tally.readers import read_file

DAY = date(2026, 12, 12)


def test_honey_file(stalls, write):
    path = write("h.csv",
                 "Datum;Was;Stück;Betrag\n"
                 "12.12.2026;Waldhonig 500g;2;24,00\n"
                 "12.12.2026;Kerze;1;Fr. 6.-\n"
                 ";Summe;;30,00\n")
    result = read_file(path, stalls["honey"], DAY)
    assert [s.amount_cents for s in result.sales] == [2400, 600]
    assert result.rejects == []


def test_pottery_price_is_per_piece(stalls, write):
    path = write("p.csv",
                 "Sold on,Description,Price,Count\n"
                 "Dec 12 2026,Mug,£9.50,3\n")
    [sale] = read_file(path, stalls["pottery"], DAY).sales
    assert sale.amount_cents == 2850
    assert sale.day == DAY


def test_broken_rows_are_set_aside(stalls, write):
    path = write("b.csv",
                 "date,item,qty,total\n"
                 "2026-12-12,Rye,1,4.20\n"
                 "2026-13-12,Rye,1,4.20\n"
                 "2026-12-12,,1,4.20\n"
                 "2027-12-12,Rye,1,4.20\n"
                 "2026-12-12,Rye,1,four\n")
    result = read_file(path, stalls["bread"], DAY)
    assert len(result.sales) == 1
    assert [r.line for r in result.rejects] == [3, 4, 5, 6]


def test_missing_column(stalls, write):
    path = write("w.csv", "when\twhat\tpaid\n")
    result = read_file(path, stalls["wool"], DAY)
    assert "how_many" in result.rejects[0].reason


def test_return_is_negative(stalls, write):
    path = write("w.csv", "when\twhat\thow_many\tpaid\n12/12/26\tSocks\t-1\t90\n")
    [sale] = read_file(path, stalls["wool"], DAY).sales
    assert sale.amount_cents == -9000
