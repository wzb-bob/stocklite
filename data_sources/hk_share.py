# data_sources/hk_share.py
import os
os.environ['no_proxy'] = '*'

import pandas as pd
from core.cache import get_or_fetch
from config import CACHE_TTL_REALTIME, CACHE_TTL_KLINE_DAILY, CACHE_TTL_STOCK_LIST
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
        log_warning("hk_share", f"_patch_requests_trust_env: {e}")
        pass

_patch_requests_trust_env()


def get_hk_realtime(code: str) -> pd.DataFrame:
    try:
        return fetch_with_protection(f"hk_rt:{code}", _get_hk_realtime, 30, 2, 1.0, code)
    except Exception as e:
        log_warning("hk_share", f"get_hk_realtime({code}): {e}")
        return pd.DataFrame()


def _get_hk_realtime(code: str) -> pd.DataFrame:
    # Strategy 1: Sina Finance HTTP (fast, no TLS issues)
    try:
        from data_sources.sina_finance import get_sina_realtime_hk
        data = get_sina_realtime_hk(code)
        if data:
            return pd.DataFrame([data])
    except Exception as e:
        log_warning("hk_share", f"Realtime:Sina({code}): {e}")
        pass
    # Strategy 2: akshare / Eastmoney
    try:
        import akshare as ak
        def _fetch():
            df = ak.stock_hk_spot_em()
            filtered = df[df["代码"] == code]
            if filtered.empty:
                return None
            return filtered.iloc[0].to_dict()
        data = get_or_fetch(f"hk_rt:{code}", _fetch, CACHE_TTL_REALTIME)
        if data:
            return pd.DataFrame([data])
    except Exception as e:
        log_warning("hk_share", f"Realtime:Eastmoney({code}): {e}")
        pass
    try:
        from data_sources.demo import get_demo_realtime
        result = get_demo_realtime(code)
        if not result.empty:
            return result
    except Exception as e:
        log_warning("hk_share", f"Realtime:Demo({code}): {e}")
        pass
    log_warning("hk_share", f"Realtime({code}): all strategies failed")
    return pd.DataFrame()


def get_hk_kline(code: str, period: str = "daily", count: int = 120) -> pd.DataFrame:
    try:
        return fetch_with_protection(f"hk_kline:{code}:{period}:{count}", _get_hk_kline, 30, 2, 1.0, code, period, count)
    except Exception as e:
        log_warning("hk_share", f"get_hk_kline({code}): {e}")
        return pd.DataFrame()


def _get_hk_kline(code: str, period: str = "daily", count: int = 120) -> pd.DataFrame:
    try:
        import akshare as ak
        def _fetch():
            df = ak.stock_hk_hist(symbol=code, period=period, adjust="qfq")
            if df is None or df.empty:
                return None
            df = df.tail(count).copy()
            df.columns = [c.lower() for c in df.columns]
            return df.to_dict(orient="records")
        data = get_or_fetch(f"hk_kline:{code}:{period}:{count}", _fetch, CACHE_TTL_KLINE_DAILY)
        if data:
            return pd.DataFrame(data)
    except Exception as e:
        log_warning("hk_share", f"Kline:Eastmoney({code}): {e}")
        pass
    try:
        from data_sources.demo import get_demo_kline
        result = get_demo_kline(code, period, count)
        if not result.empty:
            return result
    except Exception as e:
        log_warning("hk_share", f"Kline:Demo({code}): {e}")
        pass
    log_warning("hk_share", f"Kline({code}): all strategies failed")
    return pd.DataFrame()


def get_hk_stock_list() -> pd.DataFrame:
    try:
        import akshare as ak
        def _fetch():
            df = ak.stock_hk_spot_em()
            return df[["代码", "名称"]].to_dict(orient="records")
        data = get_or_fetch("hk_stock_list", _fetch, CACHE_TTL_STOCK_LIST)
        if data:
            return pd.DataFrame(data)
    except Exception as e:
        log_warning("hk_share", f"StockList:Eastmoney: {e}")
        pass
    log_warning("hk_share", "StockList: all strategies failed, falling back to demo data")
    from data_sources.demo import DEMO_STOCKS
    hk_stocks = [(code, info["name"]) for code, info in DEMO_STOCKS.items() if info["market"] == "港股"]
    return pd.DataFrame(hk_stocks, columns=["代码", "名称"])
