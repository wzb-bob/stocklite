# tests/test_deep_link.py
from core.deep_link import generate_trade_clipboard, generate_broker_links


def test_generate_trade_clipboard():
    text = generate_trade_clipboard("600519", "茅台", 1850.0, 100, 185000, 1795.0, 1920.0)
    assert "600519" in text and "茅台" in text and "1850.00" in text and "1795.00" in text


def test_generate_broker_links():
    links = generate_broker_links("600519")
    assert "ths" in links
    assert "600519" in links["ths"]["deep_link"]
