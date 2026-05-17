# data_sources/demo.py
"""Demo data fallback when real data sources are unavailable."""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta


def _generate_ohlcv(base_price, days=250, seed=42, trend=0.0003):
    """Generate realistic OHLCV data for demo purposes."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(end=datetime.now(), periods=days, freq="B")
    returns = rng.normal(trend, 0.02, days)
    close = base_price * np.cumprod(1 + returns)
    open_p = close * (1 + rng.normal(0, 0.005, days))
    high = np.maximum(open_p, close) * (1 + abs(rng.normal(0, 0.008, days)))
    low = np.minimum(open_p, close) * (1 - abs(rng.normal(0, 0.008, days)))
    volume = rng.integers(1_000_000, 20_000_000, days)
    return pd.DataFrame({
        "date": dates, "open": open_p, "high": high,
        "low": low, "close": close, "volume": volume,
    })


# Popular stock demo data presets
DEMO_STOCKS = {
    "600519": {"name": "贵州茅台", "market": "A股", "base_price": 1480},
    "000858": {"name": "五粮液", "market": "A股", "base_price": 132},
    "002594": {"name": "比亚迪", "market": "A股", "base_price": 245},
    "300750": {"name": "宁德时代", "market": "A股", "base_price": 188},
    "688981": {"name": "中芯国际", "market": "A股", "base_price": 52},
    "601318": {"name": "中国平安", "market": "A股", "base_price": 42},
    "00700": {"name": "腾讯控股", "market": "港股", "base_price": 385},
    "AAPL": {"name": "Apple Inc.", "market": "美股", "base_price": 195},
    "TSLA": {"name": "Tesla Inc.", "market": "美股", "base_price": 248},
    "BABA": {"name": "阿里巴巴", "market": "美股", "base_price": 85},
}


def get_demo_kline(code: str, period: str = "daily", count: int = 250) -> pd.DataFrame:
    info = DEMO_STOCKS.get(code)
    if not info:
        # Generate generic demo data for unknown codes
        seed = sum(ord(c) for c in code)
        return _generate_ohlcv(50, count, seed)
    df = _generate_ohlcv(info["base_price"], count, seed=hash(code) % 2**31)
    if period == "weekly":
        df = df.set_index("date").resample("W-FRI").agg({
            "open": "first", "high": "max", "low": "min",
            "close": "last", "volume": "sum",
        }).dropna().reset_index()
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    elif period == "monthly":
        df = df.set_index("date").resample("ME").agg({
            "open": "first", "high": "max", "low": "min",
            "close": "last", "volume": "sum",
        }).dropna().reset_index()
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return df.tail(count)


def get_demo_realtime(code: str) -> pd.DataFrame:
    info = DEMO_STOCKS.get(code)
    if not info:
        return pd.DataFrame()
    df = _generate_ohlcv(info["base_price"], 5, seed=hash(code) % 2**31)
    last_close = df["close"].iloc[-1]
    pct_change = (df["close"].iloc[-1] - df["close"].iloc[-2]) / df["close"].iloc[-2]
    return pd.DataFrame([{
        "代码": code,
        "名称": info["name"],
        "最新价": round(last_close, 2),
        "涨跌幅": round(pct_change, 4),
        "成交量": int(df["volume"].iloc[-1]),
        "最高": round(df["high"].iloc[-1], 2),
        "最低": round(df["low"].iloc[-1], 2),
        "今开": round(df["open"].iloc[-1], 2),
    }])


def is_demo_stock(code: str) -> bool:
    return code in DEMO_STOCKS
