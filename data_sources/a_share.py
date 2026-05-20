# data_sources/a_share.py
import os
os.environ['no_proxy'] = '*'

import pandas as pd
from core.cache import get_or_fetch
from config import CACHE_TTL_REALTIME, CACHE_TTL_KLINE_DAILY, CACHE_TTL_STOCK_LIST, CACHE_TTL_FINANCIAL
from utils.network import fetch_with_protection
from utils.logger import log_warning

# Disable system proxy for all requests sessions (aksquare uses requests internally)
def _patch_requests_trust_env():
    try:
        import requests
        _orig = requests.Session.__init__
        def _patched(self, *a, **kw):
            _orig(self, *a, **kw)
            self.trust_env = False
        requests.Session.__init__ = _patched
    except Exception:
        pass

_patch_requests_trust_env()


def _is_data_available() -> bool:
    """Quick check if akshare can reach Eastmoney."""
    try:
        import requests
        s = requests.Session()
        s.trust_env = False
        r = s.get("https://push2his.eastmoney.com", timeout=3)
        return r.status_code < 500
    except Exception as e:
        log_warning("a_share", f"Eastmoney连通性检查失败: {e}")
        return False


def get_a_share_realtime(code: str) -> pd.DataFrame:
    try:
        return fetch_with_protection(f"a_rt:{code}", _get_a_share_realtime, 30, 2, 1.0, code)
    except Exception as e:
        log_warning("a_share", f"实时行情全部策略失败({code}): {e}")
        return pd.DataFrame()


def _get_a_share_realtime(code: str) -> pd.DataFrame:
    # Strategy 1: Sina Finance HTTP (no TLS issues)
    try:
        from data_sources.sina_finance import get_sina_realtime
        data = get_sina_realtime([code])
        if code in data:
            return pd.DataFrame([data[code]])
    except Exception as e:
        log_warning("a_share", f"Realtime:Sina({code}): {e}")
    # Strategy 2: akshare / Eastmoney
    try:
        import akshare as ak
        def _fetch():
            df = ak.stock_zh_a_spot_em()
            filtered = df[df["代码"] == code]
            if filtered.empty:
                return None
            return filtered.iloc[0].to_dict()
        data = get_or_fetch(f"a_rt:{code}", _fetch, CACHE_TTL_REALTIME)
        if data:
            return pd.DataFrame([data])
    except Exception as e:
        log_warning("a_share", f"Realtime:Eastmoney({code}): {e}")
    # Strategy 3: Demo data fallback
    try:
        from data_sources.demo import get_demo_realtime
        result = get_demo_realtime(code)
        if not result.empty:
            return result
    except Exception as e:
        log_warning("a_share", f"Realtime:Demo({code}): {e}")
    return pd.DataFrame()


def get_a_share_kline(code: str, period: str = "daily", count: int = 120) -> pd.DataFrame:
    try:
        return fetch_with_protection(f"a_kline:{code}:{period}:{count}", _get_a_share_kline, 30, 2, 1.0, code, period, count)
    except Exception as e:
        log_warning("a_share", f"K线全部策略失败({code}): {e}")
        return pd.DataFrame()


def _get_a_share_kline(code: str, period: str = "daily", count: int = 120) -> pd.DataFrame:
    # Strategy 1: Sina Finance HTTP (no TLS issues)
    try:
        from data_sources.sina_finance import get_sina_kline
        df = get_sina_kline(code, period, count)
        if not df.empty:
            return df
    except Exception as e:
        log_warning("a_share", f"Kline:Sina({code}): {e}")
    # Strategy 2: akshare / Eastmoney
    try:
        import akshare as ak
        def _fetch():
            df = ak.stock_zh_a_hist(symbol=code, period=period, adjust="qfq")
            if df is None or df.empty:
                return None
            df = df.tail(count).copy()
            df.columns = [c.lower() for c in df.columns]
            return df.to_dict(orient="records")
        data = get_or_fetch(f"a_kline:{code}:{period}:{count}", _fetch, CACHE_TTL_KLINE_DAILY)
        if data:
            return pd.DataFrame(data)
    except Exception as e:
        log_warning("a_share", f"Kline:Eastmoney({code}): {e}")
    # Strategy 3: Demo data fallback
    try:
        from data_sources.demo import get_demo_kline
        result = get_demo_kline(code, period, count)
        if not result.empty:
            return result
    except Exception as e:
        log_warning("a_share", f"Kline:Demo({code}): {e}")
    return pd.DataFrame()


def get_a_share_stock_list() -> pd.DataFrame:
    try:
        import akshare as ak
        def _fetch():
            df = ak.stock_zh_a_spot_em()
            return df[["代码", "名称"]].to_dict(orient="records")
        data = get_or_fetch("a_stock_list", _fetch, CACHE_TTL_STOCK_LIST)
        if data:
            return pd.DataFrame(data)
    except Exception as e:
        log_warning("a_share", f"StockList:akshare失败: {e}")
    # Fallback to demo stock list
    from data_sources.demo import DEMO_STOCKS
    a_stocks = [(code, info["name"]) for code, info in DEMO_STOCKS.items() if info["market"] == "A股"]
    return pd.DataFrame(a_stocks, columns=["代码", "名称"])


def get_a_share_financial(code: str) -> dict:
    try:
        import akshare as ak
        def _fetch():
            df = ak.stock_financial_abstract_ths(symbol=code, indicator="按报告期")
            if df is None or df.empty:
                return None
            latest = df.iloc[0].to_dict()
            return {"pe": latest.get("市盈率"), "pb": latest.get("市净率"),
                    "roe": latest.get("净资产收益率"),
                    "revenue_yoy": latest.get("营业收入同比增长率"),
                    "profit_yoy": latest.get("净利润同比增长率")}
        return get_or_fetch(f"a_fin:{code}", _fetch, CACHE_TTL_FINANCIAL) or {}
    except Exception as e:
        log_warning("a_share", f"Financial数据失败({code}): {e}")
        return {}
