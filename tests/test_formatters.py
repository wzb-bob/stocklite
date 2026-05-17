# tests/test_formatters.py
from utils.formatters import fmt_price, fmt_pct, fmt_volume, pct_color, up_down_emoji, fmt_amount


def test_fmt_price():
    assert fmt_price(1850.50) == "1850.50"
    assert fmt_price(8.1) == "8.10"
    assert fmt_price(None) == "--"


def test_fmt_pct():
    assert fmt_pct(0.023) == "+2.30%"
    assert fmt_pct(-0.015) == "-1.50%"
    assert fmt_pct(0) == "0.00%"


def test_pct_color():
    assert pct_color(0.02) == "green"
    assert pct_color(-0.01) == "red"
    assert pct_color(0) == "gray"


def test_up_down_emoji():
    assert up_down_emoji(0.01) == "▲"
    assert up_down_emoji(-0.01) == "▼"
    assert up_down_emoji(0) == "—"


def test_fmt_amount():
    assert fmt_amount(50000) == "5.00万"
    assert fmt_amount(100000000) == "1.00亿"
    assert fmt_amount(123.45) == "123.45"
    assert fmt_amount(None) == "--"
