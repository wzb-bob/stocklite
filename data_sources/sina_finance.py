"""Sina Finance HTTP API data source — no TLS renegotiation issues on Windows.
Supports A-shares, HK stocks, US stocks, and global indices."""
import re
import json
import pandas as pd
import requests
from datetime import datetime

from utils.logger import log_warning


SINA_REALTIME_URL = "http://hq.sinajs.cn/list={codes}"
SINA_KLINE_URL = ("http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
                  "CN_MarketData.getKLineData?symbol={symbol}&scale={scale}&ma=no&datalen={count}")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://finance.sina.com.cn",
}

SCALE_MAP = {
    "daily": 240,
    "weekly": 1200,
    "monthly": 7200,
}


def _sina_code(code: str) -> str:
    """Convert stock code to Sina format: sh600519 or sz000001."""
    if code.startswith(("sh", "sz")):
        return code
    if code.startswith(("6", "5", "9")):
        return f"sh{code}"
    return f"sz{code}"


def get_sina_realtime(codes: list) -> dict:
    """Fetch realtime quotes for one or more A-share stock codes.

    Returns dict: {code: {名称, 今开, 昨收, 最新价, 最高, 最低, 成交量, 成交额, 日期, 时间, 涨跌幅}}
    """
    sina_codes = [_sina_code(c) for c in codes]
    url = SINA_REALTIME_URL.format(codes=",".join(sina_codes))
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.get(url, headers=HEADERS, timeout=5)
        r.encoding = "gbk"
        text = r.text
    except Exception as e:
        log_warning("sina_finance", f"get_sina_realtime: {e}")
        return {}

    results = {}
    for code, sina_code in zip(codes, sina_codes):
        pattern = rf'var hq_str_{sina_code}="([^"]*)"'
        m = re.search(pattern, text)
        if not m:
            continue
        fields = m.group(1).split(",")
        if len(fields) < 32:
            continue
        results[code] = {
            "名称": fields[0],
            "今开": _float(fields[1]),
            "昨收": _float(fields[2]),
            "最新价": _float(fields[3]),
            "最高": _float(fields[4]),
            "最低": _float(fields[5]),
            "成交量": _float(fields[8]),
            "成交额": _float(fields[9]),
            "日期": fields[30],
            "时间": fields[31],
            "涨跌幅": _pct_change(_float(fields[3]), _float(fields[2])),
        }
    return results


def get_sina_kline(code: str, period: str = "daily", count: int = 250) -> pd.DataFrame:
    """Fetch K-line data from Sina Finance.

    Returns DataFrame with columns: 日期, 开盘, 最高, 最低, 收盘, 成交量
    """
    sina_sym = _sina_code(code)
    scale = SCALE_MAP.get(period, 240)
    url = SINA_KLINE_URL.format(symbol=sina_sym, scale=scale, count=count + 10)
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.get(url, headers=HEADERS, timeout=10)
        data = r.json()
    except Exception as e:
        log_warning("sina_finance", f"get_sina_kline: {e}")
        return pd.DataFrame()

    if not data or not isinstance(data, list):
        return pd.DataFrame()

    rows = []
    for item in data:
        try:
            rows.append({
                "日期": str(item.get("day", "")),
                "开盘": _float(item.get("open")),
                "最高": _float(item.get("high")),
                "最低": _float(item.get("low")),
                "收盘": _float(item.get("close")),
                "成交量": _float(item.get("volume")),
            })
        except Exception as e:
            log_warning("sina_finance", f"get_sina_kline parse item: {e}")
            continue

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    df = df[df["收盘"].notna() & (df["收盘"] > 0)]
    return df.tail(count)


def _float(val) -> float:
    """Parse to float, return NaN on failure."""
    if val is None:
        return float("nan")
    try:
        return float(str(val))
    except (ValueError, TypeError):
        return float("nan")


def _pct_change(current: float, prev: float) -> float:
    """Calculate percentage change in decimal form (0.05 = 5%)."""
    if prev and prev != 0 and not (isinstance(current, float) and pd.isna(current)) and not (isinstance(prev, float) and pd.isna(prev)):
        return (current - prev) / prev
    return 0.0


# ============================================================
# HK Stock Real-time
# ============================================================

def get_sina_realtime_hk(code: str) -> dict:
    """Fetch HK realtime quote via Sina Finance HTTP.

    Returns dict: {名称, 最新价, 涨跌幅, 今开, 昨收, 最高, 最低, 成交量, 成交额, 日期, 时间}
    """
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.get(f"http://hq.sinajs.cn/list=hk{code}", headers=HEADERS, timeout=5)
        r.encoding = "gbk"
        text = r.text
    except Exception as e:
        log_warning("sina_finance", f"get_sina_realtime_hk: {e}")
        return {}

    m = re.search(rf'var hq_str_hk{code}="([^"]*)"', text)
    if not m:
        return {}
    fields = m.group(1).split(",")
    if len(fields) < 19:
        return {}

    return {
        "名称": fields[1],
        "今开": _float(fields[4]),
        "昨收": _float(fields[3]),
        "最新价": _float(fields[2]),
        "最高": _float(fields[5]),
        "最低": _float(fields[6]),
        "成交量": _float(fields[12]),
        "成交额": _float(fields[11]),
        "日期": fields[17] if len(fields) > 17 else "",
        "时间": fields[18] if len(fields) > 18 else "",
        "涨跌幅": _float(fields[8]) / 100.0,
    }


# ============================================================
# US Stock Real-time
# ============================================================

def get_sina_realtime_us(code: str) -> dict:
    """Fetch US realtime quote via Sina Finance HTTP.

    Returns dict: {名称, 最新价, 涨跌幅, 今开, 昨收, 最高, 最低, 成交量, 成交额, 日期, 时间}
    """
    cl = code.lower()
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.get(f"http://hq.sinajs.cn/list=gb_{cl}", headers=HEADERS, timeout=5)
        r.encoding = "gbk"
        text = r.text
    except Exception as e:
        log_warning("sina_finance", f"get_sina_realtime_us: {e}")
        return {}

    m = re.search(rf'var hq_str_gb_{cl}="([^"]*)"', text)
    if not m:
        return {}
    fields = m.group(1).split(",")
    if len(fields) < 13:
        return {}

    ts = fields[3]
    date_str = ts.split(" ")[0] if " " in ts else ts

    return {
        "名称": fields[0],
        "今开": _float(fields[5]),
        "昨收": _float(fields[9]),
        "最新价": _float(fields[1]),
        "最高": _float(fields[6]),
        "最低": _float(fields[7]),
        "成交量": _float(fields[10]),
        "成交额": _float(fields[12]) if len(fields) > 12 else 0.0,
        "日期": date_str,
        "时间": ts,
        "涨跌幅": _float(fields[4]) / 100.0,
    }


# ============================================================
# Global Indices
# ============================================================

INDEX_CODE_MAP = {
    "sh000001": "s_sh000001",
    "sz399001": "s_sz399001",
    "hsi": "int_hangseng",
    "ndx": "int_nasdaq",
    "spx": "int_sp500",
}


def get_sina_realtime_indices(codes: list = None) -> dict:
    """Fetch live index quotes. Returns dict keyed by friendly code.

    Default codes: sh000001(上证), sz399001(深证), hsi(恒生), ndx(纳斯达克), spx(标普500)
    Each value: {名称, 最新价, 涨跌额, 涨跌幅}
    """
    if codes is None:
        codes = list(INDEX_CODE_MAP.keys())

    sina_codes = []
    valid_keys = []
    for c in codes:
        sc = INDEX_CODE_MAP.get(c)
        if sc:
            sina_codes.append(sc)
            valid_keys.append(c)

    if not sina_codes:
        return {}

    url = "http://hq.sinajs.cn/list=" + ",".join(sina_codes)
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.get(url, headers=HEADERS, timeout=5)
        r.encoding = "gbk"
        text = r.text
    except Exception as e:
        log_warning("sina_finance", f"get_sina_realtime_indices: {e}")
        return {}

    results = {}
    for key, sina_code in zip(valid_keys, sina_codes):
        m = re.search(rf'var hq_str_{sina_code}="([^"]*)"', text)
        if not m:
            continue
        fields = m.group(1).split(",")
        if len(fields) < 4:
            continue

        if key in ("sh000001", "sz399001"):
            results[key] = {
                "名称": fields[0],
                "最新价": _float(fields[1]),
                "涨跌额": _float(fields[2]),
                "涨跌幅": _float(fields[3]) / 100.0,
                "成交量": _float(fields[4]) if len(fields) > 4 else 0,
                "成交额": _float(fields[5]) if len(fields) > 5 else 0,
            }
        else:
            results[key] = {
                "名称": fields[0],
                "最新价": _float(fields[1]),
                "涨跌额": _float(fields[2]),
                "涨跌幅": _float(fields[3]) / 100.0,
            }

    return results
