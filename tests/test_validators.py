# tests/test_validators.py
from utils.validators import detect_market, is_valid_stock_code, normalize_code


def test_detect_market_a_share():
    assert detect_market("600519") == "A股"
    assert detect_market("000001") == "A股"
    assert detect_market("300750") == "A股"


def test_detect_market_hk():
    assert detect_market("00700") == "港股"


def test_detect_market_us():
    assert detect_market("AAPL") == "美股"


def test_detect_market_unknown():
    assert detect_market("12") == "未知"


def test_is_valid_stock_code():
    assert is_valid_stock_code("600519") is True
    assert is_valid_stock_code("") is False


def test_normalize_code():
    assert normalize_code("sh600519") == "600519"
    assert normalize_code("600519.SH") == "600519"
