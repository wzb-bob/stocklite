# tests/test_data_sources.py
import pytest
from data_sources.a_share import get_a_share_realtime, get_a_share_kline, get_a_share_stock_list
from data_sources.hk_share import get_hk_realtime, get_hk_kline
from data_sources.us_share import get_us_realtime, get_us_kline


def test_get_a_share_realtime():
    df = get_a_share_realtime("600519")
    assert not df.empty, "Should return data for 600519"


def test_get_a_share_kline():
    df = get_a_share_kline("600519", count=30)
    assert not df.empty
    assert len(df) <= 30


def test_get_a_share_stock_list():
    df = get_a_share_stock_list()
    assert not df.empty
    assert len(df) > 1000


def test_get_hk_realtime():
    df = get_hk_realtime("00700")
    assert not df.empty, "Should return data for 00700 (Tencent)"


def test_get_hk_kline():
    df = get_hk_kline("00700", count=30)
    assert not df.empty


def test_get_us_realtime():
    df = get_us_realtime("AAPL")
    assert not df.empty, "Should return data for AAPL"


def test_get_us_kline():
    df = get_us_kline("AAPL", count=30)
    assert not df.empty
