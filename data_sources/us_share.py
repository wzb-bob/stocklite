# data_sources/us_share.py
import os
os.environ['no_proxy'] = '*'

import pandas as pd
from core.cache import get_or_fetch
from config import CACHE_TTL_REALTIME, CACHE_TTL_KLINE_DAILY
from utils.network import fetch_with_protection
from utils.logger import log_warning

# Disable system proxy for all requests sessions
def _patch_requests_trust_env():
    try:
        import requests
        _orig = requests.Session.__init__
        def _patched(self, *a, **kw):
            _orig(self, *a, **kw)
            self.trust_env = False
        requests.Session.__init__ = _patched
    except Exception as e:
        log_warning("us_share", f"_patch_requests_trust_env: {e}")
        pass

_patch_requests_trust_env()


def get_us_realtime(code: str) -> pd.DataFrame:
    try:
        return fetch_with_protection(f"us_rt:{code}", _get_us_realtime, 30, 2, 1.0, code)
    except Exception as e:
        log_warning("us_share", f"实时行情全部策略失败({code}): {e}")
        return pd.DataFrame()


def _get_us_realtime(code: str) -> pd.DataFrame:
    # Strategy 1: Sina Finance HTTP (fast, no yfinance delay)
    try:
        from data_sources.sina_finance import get_sina_realtime_us
        data = get_sina_realtime_us(code)
        if data:
            return pd.DataFrame([data])
    except Exception as e:
        log_warning("us_share", f"Realtime:Sina({code}): {e}")
        pass
    # Strategy 2: yfinance
    try:
        import yfinance as yf
        def _fetch():
            ticker = yf.Ticker(code)
            info = ticker.info or {}
            fast = ticker.fast_info or {}
            return {
                "代码": code,
                "名称": info.get("longName", info.get("shortName", code)),
                "最新价": fast.get("lastPrice") or info.get("currentPrice"),
                "涨跌幅": info.get("regularMarketChangePercent"),
                "成交量": info.get("regularMarketVolume"),
            }
        data = get_or_fetch(f"us_rt:{code}", _fetch, CACHE_TTL_REALTIME)
        if data:
            return pd.DataFrame([data])
    except Exception as e:
        log_warning("us_share", f"Realtime:yfinance({code}): {e}")
        pass
    try:
        from data_sources.demo import get_demo_realtime
        result = get_demo_realtime(code)
        if not result.empty:
            return result
    except Exception as e:
        log_warning("us_share", f"Realtime:Demo({code}): {e}")
        pass
    return pd.DataFrame()


def get_us_kline(code: str, period: str = "daily", count: int = 120) -> pd.DataFrame:
    try:
        return fetch_with_protection(f"us_kline:{code}:{period}:{count}", _get_us_kline, 30, 2, 1.0, code, period, count)
    except Exception as e:
        log_warning("us_share", f"K线全部策略失败({code}): {e}")
        return pd.DataFrame()


def _get_us_kline(code: str, period: str = "daily", count: int = 120) -> pd.DataFrame:
    try:
        import yfinance as yf
        interval_map = {"daily": "1d", "weekly": "1wk", "monthly": "1mo"}
        def _fetch():
            ticker = yf.Ticker(code)
            df = ticker.history(period="6mo", interval=interval_map.get(period, "1d"))
            if df.empty:
                return None
            df = df.tail(count).reset_index()
            df.columns = [c.lower() for c in df.columns]
            return df.to_dict(orient="records")
        data = get_or_fetch(f"us_kline:{code}:{period}:{count}", _fetch, CACHE_TTL_KLINE_DAILY)
        if data:
            return pd.DataFrame(data)
    except Exception as e:
        log_warning("us_share", f"Kline:yfinance({code}): {e}")
        pass
    try:
        from data_sources.demo import get_demo_kline
        result = get_demo_kline(code, period, count)
        if not result.empty:
            return result
    except Exception as e:
        log_warning("us_share", f"Kline:Demo({code}): {e}")
        pass
    return pd.DataFrame()
