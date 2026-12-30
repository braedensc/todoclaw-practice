import pytest

from tally.amounts import BadAmount, convert, format_cents, parse_cents, parse_qty


@pytest.mark.parametrize("text, decimal, cents", [
    ("3.50", ".", 350),
    ("£14.00", ".", 1400),
    ("1,250.00", ".", 125000),
    ("12,50", ",", 1250),
    ("1'250,50", ",", 125050),
    ("Fr. 8.-", ",", 800),
    ("120 kr", ",", 12000),
    ("-4,00", ",", -400),
])
def test_parse_cents(text, decimal, cents):
    assert parse_cents(text, decimal) == cents


@pytest.mark.parametrize("text", ["", "  ", "twelve", "NaN", None])
def test_bad_amounts(text):
    with pytest.raises(BadAmount):
        parse_cents(text)


def test_qty():
    assert parse_qty("") == 1
    assert parse_qty("3x") == 3
    assert parse_qty("-1") == -1
    with pytest.raises(BadAmount):
        parse_qty("a few")


def test_format_and_convert():
    assert format_cents(5) == "0.05"
    assert format_cents(-1234) == "-12.34"
    assert convert(1000, "0.8") == 1250
