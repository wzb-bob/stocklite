# core/signals.py
import pandas as pd
from utils.indicators import compute_all_indicators


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    col_map = {}
    for c in df.columns:
        cl = c.lower()
        if "date" in cl or "日期" in cl: col_map[c] = "date"
        elif "open" in cl or "开盘" in cl: col_map[c] = "open"
        elif "high" in cl or "最高" in cl: col_map[c] = "high"
        elif "low" in cl or "最低" in cl: col_map[c] = "low"
        elif "close" in cl or "收盘" in cl: col_map[c] = "close"
        elif "volume" in cl or "成交" in cl: col_map[c] = "volume"
    return df.rename(columns=col_map)


def compute_signal_stars(df: pd.DataFrame, risk_style: str = "balanced") -> int:
    """Compute 0-5 star buy signal rating from K-line data."""
    if df.empty or len(df) < 60:
        return 0

    df = _normalize(df)
    ind = compute_all_indicators(df)
    stars = 0
    close = df["close"]
    volume = df.get("volume", pd.Series())

    # MACD golden cross
    macd = ind.get("macd", pd.Series())
    macd_sig = ind.get("macd_signal", pd.Series())
    if len(macd) >= 2 and len(macd_sig) >= 2:
        if macd.iloc[-1] > macd_sig.iloc[-1] and macd.iloc[-2] <= macd_sig.iloc[-2]:
            stars += 1

    # RSI healthy zone
    rsi = ind.get("rsi", pd.Series())
    if len(rsi) > 0 and pd.notna(rsi.iloc[-1]):
        rsi_val = rsi.iloc[-1]
        if 30 <= rsi_val <= 70:
            stars += 1

    # KDJ golden cross
    k = ind.get("k", pd.Series())
    d = ind.get("d", pd.Series())
    if len(k) >= 2 and len(d) >= 2:
        if k.iloc[-1] > d.iloc[-1] and k.iloc[-2] <= d.iloc[-2]:
            stars += 1

    # Price above MA20
    ma20 = ind.get("ma20", pd.Series())
    if len(close) > 0 and len(ma20) > 0 and pd.notna(ma20.iloc[-1]):
        if close.iloc[-1] > ma20.iloc[-1]:
            stars += 1

    # Volume expansion (5d avg > 1.2x 20d avg)
    if len(volume) >= 20:
        vol_5 = volume.iloc[-5:].mean()
        vol_20 = volume.iloc[-20:].mean()
        if vol_20 > 0 and vol_5 > vol_20 * 1.2:
            stars += 1

    return min(stars, 5)


def interpret_signal(df: pd.DataFrame, risk_style: str = "balanced") -> tuple:
    """Return (stars, reasons_list) with human-readable explanations."""
    if df.empty or len(df) < 60:
        return 0, ["数据不足，无法生成信号"]

    df = _normalize(df)
    ind = compute_all_indicators(df)
    stars = 0
    reasons = []
    warnings = []
    close = df["close"]

    # MACD
    macd = ind.get("macd", pd.Series())
    macd_sig = ind.get("macd_signal", pd.Series())
    if len(macd) >= 2 and len(macd_sig) >= 2:
        if macd.iloc[-1] > macd_sig.iloc[-1] and macd.iloc[-2] <= macd_sig.iloc[-2]:
            stars += 1
            reasons.append("MACD金叉形成")
        elif macd.iloc[-1] > macd_sig.iloc[-1]:
            reasons.append("MACD处于多头区域")
        else:
            warnings.append("MACD处于空头区域")

    # RSI
    rsi = ind.get("rsi", pd.Series())
    if len(rsi) > 0 and pd.notna(rsi.iloc[-1]):
        rsi_val = rsi.iloc[-1]
        if rsi_val > 80:
            warnings.append(f"RSI超买({rsi_val:.0f})，注意回调")
        elif rsi_val < 20:
            warnings.append(f"RSI超卖({rsi_val:.0f})，可能反弹")
        elif 40 <= rsi_val <= 60:
            stars += 1
            reasons.append(f"RSI健康区间({rsi_val:.0f})")

    # KDJ
    k = ind.get("k", pd.Series())
    d = ind.get("d", pd.Series())
    if len(k) >= 2 and len(d) >= 2:
        if k.iloc[-1] > d.iloc[-1] and k.iloc[-2] <= d.iloc[-2]:
            stars += 1
            reasons.append("KDJ金叉形成")
        elif k.iloc[-1] < d.iloc[-1]:
            warnings.append("KDJ死叉区域")

    # MA
    ma20 = ind.get("ma20", pd.Series())
    ma60 = ind.get("ma60", pd.Series())
    if len(close) > 0 and len(ma20) > 0 and pd.notna(ma20.iloc[-1]):
        if len(ma60) > 0 and pd.notna(ma60.iloc[-1]) and close.iloc[-1] > ma20.iloc[-1] > ma60.iloc[-1]:
            stars += 1
            reasons.append("多头排列（价>MA20>MA60）")
        elif close.iloc[-1] > ma20.iloc[-1]:
            reasons.append("股价站上MA20")
        else:
            warnings.append("股价低于20日均线")

    # Volume
    volume = df.get("volume", pd.Series())
    if len(volume) >= 20:
        vol_5 = volume.iloc[-5:].mean()
        vol_20 = volume.iloc[-20:].mean()
        if vol_20 > 0 and vol_5 > vol_20 * 1.5:
            stars += 1
            reasons.append("成交量显著放大")

    # Risk adjustment
    if risk_style == "conservative":
        stars = max(0, stars - len(warnings))
    elif risk_style == "aggressive":
        stars = min(5, stars + min(len(warnings), 1))

    return min(stars, 5), reasons + warnings
