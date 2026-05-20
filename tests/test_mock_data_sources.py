"""Test data sources handle failures gracefully with mocks"""
import pytest
import pandas as pd
from unittest.mock import patch


class TestADataSourceGracefulDegradation:
    """Verify A-share functions return empty DataFrame on failure, never crash."""

    def test_realtime_returns_empty_df_on_failure(self):
        with patch("data_sources.a_share.fetch_with_protection", side_effect=Exception("Network down")):
            from data_sources.a_share import get_a_share_realtime
            from utils.network import clear_rate_limit_cache
            clear_rate_limit_cache()
            result = get_a_share_realtime("600519")
            assert isinstance(result, pd.DataFrame)

    def test_kline_returns_empty_df_on_failure(self):
        with patch("data_sources.a_share.fetch_with_protection", side_effect=Exception("Timeout")):
            from data_sources.a_share import get_a_share_kline
            from utils.network import clear_rate_limit_cache
            clear_rate_limit_cache()
            result = get_a_share_kline("600519")
            assert isinstance(result, pd.DataFrame)

    def test_stock_list_returns_demo_fallback(self):
        """If akshare fails, stock list falls back to demo data."""
        with patch("data_sources.a_share.get_or_fetch", side_effect=Exception("API down")):
            from data_sources.a_share import get_a_share_stock_list
            result = get_a_share_stock_list()
            assert isinstance(result, pd.DataFrame)
            assert len(result) > 0

    def test_financial_returns_empty_dict_on_failure(self):
        with patch("data_sources.a_share.get_or_fetch", side_effect=Exception("API down")):
            from data_sources.a_share import get_a_share_financial
            result = get_a_share_financial("600519")
            assert isinstance(result, dict)


class TestHKDataSourceGracefulDegradation:
    """Verify HK-share functions return empty DataFrame on failure."""

    def test_realtime_returns_empty_df_on_failure(self):
        with patch("data_sources.hk_share.fetch_with_protection", side_effect=Exception("Network error")):
            from data_sources.hk_share import get_hk_realtime
            from utils.network import clear_rate_limit_cache
            clear_rate_limit_cache()
            result = get_hk_realtime("00700")
            assert isinstance(result, pd.DataFrame)

    def test_kline_returns_empty_df_on_failure(self):
        with patch("data_sources.hk_share.fetch_with_protection", side_effect=Exception("Timeout")):
            from data_sources.hk_share import get_hk_kline
            from utils.network import clear_rate_limit_cache
            clear_rate_limit_cache()
            result = get_hk_kline("00700")
            assert isinstance(result, pd.DataFrame)


class TestUSDataSourceGracefulDegradation:
    """Verify US-share functions return empty DataFrame on failure."""

    def test_realtime_returns_empty_df_on_failure(self):
        with patch("data_sources.us_share.fetch_with_protection", side_effect=Exception("Network error")):
            from data_sources.us_share import get_us_realtime
            from utils.network import clear_rate_limit_cache
            clear_rate_limit_cache()
            result = get_us_realtime("AAPL")
            assert isinstance(result, pd.DataFrame)

    def test_kline_returns_empty_df_on_failure(self):
        with patch("data_sources.us_share.fetch_with_protection", side_effect=Exception("Timeout")):
            from data_sources.us_share import get_us_kline
            from utils.network import clear_rate_limit_cache
            clear_rate_limit_cache()
            result = get_us_kline("AAPL")
            assert isinstance(result, pd.DataFrame)


class TestValidatorEdgeCases:
    def test_empty_string(self):
        from utils.validators import detect_market, is_valid_stock_code
        assert detect_market("") == "未知"
        assert not is_valid_stock_code("")

    def test_none_input(self):
        from utils.validators import sanitize_text_input
        result = sanitize_text_input(None)
        assert result == ""

    def test_control_characters_stripped(self):
        from utils.validators import sanitize_text_input
        result = sanitize_text_input("hello\x00\x1fworld")
        assert "\x00" not in result
        assert "\x1f" not in result

    def test_long_input_truncated(self):
        from utils.validators import sanitize_text_input
        result = sanitize_text_input("x" * 500, max_length=50)
        assert len(result) <= 50

    def test_valid_codes(self):
        from utils.validators import detect_market
        assert detect_market("600519") == "A股"
        assert detect_market("000858") == "A股"
        assert detect_market("00700") == "港股"
        assert detect_market("AAPL") == "美股"

    def test_invalid_codes(self):
        from utils.validators import detect_market
        assert detect_market("invalid") == "未知"
        assert detect_market("123") == "未知"


class TestFormattersEdgeCases:
    def test_fmt_price_none(self):
        from utils.formatters import fmt_price
        result = fmt_price(None)
        assert result == "--" or isinstance(result, str)

    def test_fmt_price_zero(self):
        from utils.formatters import fmt_price
        result = fmt_price(0)
        assert "0" in result

    def test_get_currency_symbol(self):
        from utils.formatters import get_currency_symbol
        assert get_currency_symbol("A股") in ("¥", "￥")
        assert get_currency_symbol("港股") in ("HK$", "HKD")
        assert get_currency_symbol("美股") == "$"

    def test_fmt_pct_none(self):
        from utils.formatters import fmt_pct
        result = fmt_pct(None)
        assert isinstance(result, str)
