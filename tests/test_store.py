from datetime import date

from tally.readers import Sale
from tally.store import Store

DAY = date(2026, 12, 12)


def sale(key, cents=500, currency="EUR"):
    return Sale(key, "bread", DAY, "Rye", 1, cents, currency, "a.csv", 2)


def test_adding_twice_counts_once(tmp_path):
    store = Store(tmp_path / "t.db")
    assert store.add([sale("a"), sale("b")]) == 2
    assert store.add([sale("a"), sale("b")]) == 0
    assert len(store.between(DAY, DAY)) == 2


def test_missing_rates(tmp_path):
    store = Store(tmp_path / "t.db")
    store.add([sale("a", currency="CHF"), sale("b")])
    assert store.missing_rates() == [(DAY, "CHF")]
    store.save_rates(DAY, {"CHF": 0.93})
    assert store.missing_rates() == []
    assert store.rate(DAY, "CHF") == "0.93"
