# utils/indicators.py
import pandas_ta as ta
import pandas as pd


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize Chinese or English OHLCV column names to English."""
    df = df.copy()
    col_map = {}
    for c in df.columns:
        cl = c.lower()
        if "date" in cl or "日期" in cl:
            col_map[c] = "date"
        elif "open" in cl or "开盘" in cl:
            col_map[c] = "open"
        elif "high" in cl or "最高" in cl:
            col_map[c] = "high"
        elif "low" in cl or "最低" in cl:
            col_map[c] = "low"
        elif "close" in cl or "收盘" in cl:
            col_map[c] = "close"
        elif "volume" in cl or "成交" in cl:
            col_map[c] = "volume"
    return df.rename(columns=col_map)


def compute_all_indicators(df: pd.DataFrame) -> dict:
    """Compute MACD, RSI, KDJ, Bollinger Bands, MAs from OHLCV DataFrame.

    Accepts Chinese or English columns: 开盘/open, 最高/high, 最低/low, 收盘/close, 成交量/volume
    Returns dict of {indicator_name: pd.Series}
    """
    df = _normalize_columns(df)
    close = df["close"]
    high = df.get("high", close)
    low = df.get("low", close)

    results = {}

    # MACD
    macd_df = ta.macd(close)
    if macd_df is not None:
        for col in macd_df.columns:
            cl = col.lower()
            if "macdh" in cl:
                results["macd_hist"] = macd_df[col]
            elif "macds" in cl:
                results["macd_signal"] = macd_df[col]
            elif "macd" in cl:
                results["macd"] = macd_df[col]

    # RSI (14)
    rsi = ta.rsi(close, length=14)
    if rsi is not None:
        results["rsi"] = rsi

    # KDJ (Stochastic)
    stoch = ta.stoch(high, low, close)
    if stoch is not None:
        cols_lower = {c.lower(): c for c in stoch.columns}
        for key, orig in cols_lower.items():
            if "k" in key and "d" not in key:
                results["k"] = stoch[orig]
            elif "d" in key:
                results["d"] = stoch[orig]
        if "k" in results and "d" in results:
            results["j"] = 3 * results["k"] - 2 * results["d"]

    # Bollinger Bands (20, 2)
    bb = ta.bbands(close, length=20, std=2)
    if bb is not None:
        for col in bb.columns:
            cl = col.lower()
            if cl.startswith("bbu_"):
                results["bb_upper"] = bb[col]
            elif cl.startswith("bbm_"):
                results["bb_middle"] = bb[col]
            elif cl.startswith("bbl_"):
                results["bb_lower"] = bb[col]

    # Moving Averages
    results["ma5"] = ta.sma(close, length=5)
    results["ma20"] = ta.sma(close, length=20)
    results["ma60"] = ta.sma(close, length=60)

    return results
