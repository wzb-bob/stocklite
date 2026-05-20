# core/signals.py
"""Technical signal engine: 0-5 star composite rating from multi-indicator analysis.

Indicators evaluated: MACD, RSI, KDJ, Bollinger Bands, MA crossovers, volume.
Each contributes up to 1 point. Risk style tunes final score.
"""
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
    """Compute 0-5 star composite buy signal from K-line data.

    Scoring rubric (up to 1 point each):
      - MACD: golden cross or bullish divergence
      - RSI:  healthy zone (30-70) or oversold bounce
      - KDJ:  golden cross (K line crosses above D)
      - MA:   golden cross (MA5 > MA20) or bullish alignment
      - BB:   price near lower band (oversold) or squeezing before breakout
      - Volume: expansion confirmation

    Risk styles:
      conservative — penalizes warnings, favors safety (lower stars)
      balanced     — neutral scoring
      aggressive   — rewards even tentative signals (higher stars)
    """
    if df.empty or len(df) < 60:
        return 0

    df = _normalize(df)
    ind = compute_all_indicators(df)
    stars = 0
    close = df["close"]
    volume = df.get("volume", pd.Series())

    # --- MACD (1pt) ---
    macd = ind.get("macd", pd.Series())
    macd_sig = ind.get("macd_signal", pd.Series())
    if len(macd) >= 2 and len(macd_sig) >= 2:
        # Golden cross: MACD crosses above signal line
        if macd.iloc[-1] > macd_sig.iloc[-1] and macd.iloc[-2] <= macd_sig.iloc[-2]:
            stars += 1
        # Already in bullish territory with rising histogram
        elif len(macd) >= 3 and macd.iloc[-1] > macd_sig.iloc[-1] and macd.iloc[-1] > macd.iloc[-2]:
            stars += 1

    # --- RSI (1pt) ---
    rsi = ind.get("rsi", pd.Series())
    if len(rsi) > 0 and pd.notna(rsi.iloc[-1]):
        rsi_val = rsi.iloc[-1]
        if 30 <= rsi_val <= 70:
            stars += 1
        # Oversold bounce: RSI was <30 and now recovering
        elif len(rsi) >= 3 and rsi.iloc[-3] < 30 and rsi.iloc[-1] > rsi.iloc[-3]:
            stars += 1

    # --- KDJ (1pt) ---
    k = ind.get("k", pd.Series())
    d = ind.get("d", pd.Series())
    if len(k) >= 2 and len(d) >= 2:
        if k.iloc[-1] > d.iloc[-1] and k.iloc[-2] <= d.iloc[-2]:
            stars += 1
        # K/D both in oversold zone (<20) and turning up
        elif len(k) >= 3 and k.iloc[-3] < 20 and k.iloc[-1] > k.iloc[-2]:
            stars += 1

    # --- MA Crossover (1pt) ---
    ma5 = ind.get("ma5", pd.Series())
    ma20 = ind.get("ma20", pd.Series())
    if len(ma5) >= 2 and len(ma20) >= 2 and pd.notna(ma5.iloc[-1]) and pd.notna(ma20.iloc[-1]):
        # Golden cross: MA5 crosses above MA20
        if ma5.iloc[-1] > ma20.iloc[-1] and ma5.iloc[-2] <= ma20.iloc[-2]:
            stars += 1
        # Bullish alignment: price > MA5 > MA20
        elif close.iloc[-1] > ma5.iloc[-1] > ma20.iloc[-1]:
            stars += 1

    # --- Bollinger Bands (1pt) ---
    bb_lower = ind.get("bb_lower", pd.Series())
    bb_middle = ind.get("bb_middle", pd.Series())
    bb_upper = ind.get("bb_upper", pd.Series())
    if len(close) >= 2 and len(bb_lower) > 0 and pd.notna(bb_lower.iloc[-1]):
        # Price near lower band (potential oversold) and starting to bounce
        if close.iloc[-1] <= bb_lower.iloc[-1] * 1.02 and close.iloc[-1] > close.iloc[-2]:
            stars += 1
        # Bandwidth squeezing (narrowing = imminent breakout) + price > middle
        elif len(bb_upper) >= 10 and pd.notna(bb_upper.iloc[-1]):
            bw_now = (bb_upper.iloc[-1] - bb_lower.iloc[-1]) / bb_middle.iloc[-1] if bb_middle.iloc[-1] > 0 else 0
            bw_10d = (bb_upper.iloc[-10:].mean() - bb_lower.iloc[-10:].mean()) / bb_middle.iloc[-10:].mean() if bb_middle.iloc[-10:].mean() > 0 else 0
            if bw_now < bw_10d * 0.85 and close.iloc[-1] > bb_middle.iloc[-1]:
                stars += 1

    # --- Volume Confirmation (1pt) ---
    if len(volume) >= 20:
        vol_5 = volume.iloc[-5:].mean()
        vol_20 = volume.iloc[-20:].mean()
        if vol_20 > 0 and vol_5 > vol_20 * 1.2:
            stars += 1

    # --- Risk adjustment ---
    stars = min(stars, 5)
    if risk_style == "conservative":
        stars = max(0, stars - 1)  # require stronger confirmation
    elif risk_style == "aggressive":
        stars = min(5, stars + 1)  # reward early signals

    return stars


def interpret_signal(df: pd.DataFrame, risk_style: str = "balanced") -> tuple:
    """Return (stars, reasons_list, action_dict) with detailed explanations.

    action_dict keys: direction (buy/sell/hold), stop_loss_pct, confidence
    """
    if df.empty or len(df) < 60:
        return 0, ["数据不足，无法生成信号"], {"direction": "hold", "stop_loss_pct": None, "confidence": 0}

    df = _normalize(df)
    ind = compute_all_indicators(df)
    stars = 0
    reasons = []
    warnings = []
    close = df["close"]
    volume = df.get("volume", pd.Series())

    # --- MACD ---
    macd = ind.get("macd", pd.Series())
    macd_sig = ind.get("macd_signal", pd.Series())
    macd_hist = ind.get("macd_hist", pd.Series())
    if len(macd) >= 2 and len(macd_sig) >= 2:
        if macd.iloc[-1] > macd_sig.iloc[-1] and macd.iloc[-2] <= macd_sig.iloc[-2]:
            stars += 1
            reasons.append("MACD金叉形成")
        elif macd.iloc[-1] > macd_sig.iloc[-1]:
            if len(macd_hist) >= 2 and macd_hist.iloc[-1] > macd_hist.iloc[-2]:
                reasons.append("MACD多头增强")
            else:
                reasons.append("MACD处于多头区域")
        else:
            warnings.append("MACD处于空头区域")

    # --- RSI ---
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

    # --- KDJ ---
    k = ind.get("k", pd.Series())
    d = ind.get("d", pd.Series())
    j = ind.get("j", pd.Series())
    if len(k) >= 2 and len(d) >= 2:
        if k.iloc[-1] > d.iloc[-1] and k.iloc[-2] <= d.iloc[-2]:
            stars += 1
            reasons.append("KDJ金叉形成")
        elif k.iloc[-1] < d.iloc[-1]:
            warnings.append("KDJ死叉区域")
        if len(j) > 0 and pd.notna(j.iloc[-1]):
            if j.iloc[-1] > 100:
                warnings.append("KDJ的J值超买")
            elif j.iloc[-1] < 0:
                warnings.append("KDJ的J值超卖")

    # --- MA ---
    ma5 = ind.get("ma5", pd.Series())
    ma20 = ind.get("ma20", pd.Series())
    ma60 = ind.get("ma60", pd.Series())
    if len(close) > 0 and len(ma20) > 0 and pd.notna(ma20.iloc[-1]):
        has_ma60 = len(ma60) > 0 and pd.notna(ma60.iloc[-1])
        has_ma5 = len(ma5) > 0 and pd.notna(ma5.iloc[-1])

        if has_ma60 and close.iloc[-1] > ma20.iloc[-1] > ma60.iloc[-1]:
            stars += 1
            reasons.append("多头排列（价>MA20>MA60）")
        elif has_ma5 and ma5.iloc[-1] > ma20.iloc[-1] and ma5.iloc[-2] <= ma20.iloc[-2]:
            stars += 1
            reasons.append("MA5金叉MA20")
        elif close.iloc[-1] > ma20.iloc[-1]:
            reasons.append("股价站上MA20")
        else:
            warnings.append("股价低于20日均线")

    # --- Bollinger Bands ---
    bb_lower = ind.get("bb_lower", pd.Series())
    bb_middle = ind.get("bb_middle", pd.Series())
    bb_upper = ind.get("bb_upper", pd.Series())
    if len(close) >= 2 and len(bb_lower) > 0 and pd.notna(bb_lower.iloc[-1]):
        if close.iloc[-1] <= bb_lower.iloc[-1] * 1.02:
            warnings.append("触及布林下轨，超卖区域")
            if close.iloc[-1] > close.iloc[-2]:
                stars += 1
                reasons.append("布林下轨反弹")
        elif close.iloc[-1] >= bb_upper.iloc[-1] * 0.98:
            warnings.append("触及布林上轨，超买区域")
        else:
            # Check for squeeze (bandwidth narrowing = breakout imminent)
            if len(bb_upper) >= 10 and pd.notna(bb_upper.iloc[-1]) and pd.notna(bb_middle.iloc[-1]):
                bw_now = (bb_upper.iloc[-1] - bb_lower.iloc[-1]) / bb_middle.iloc[-1] if bb_middle.iloc[-1] > 0 else 0
                bw_10d = (bb_upper.iloc[-10:].mean() - bb_lower.iloc[-10:].mean()) / bb_middle.iloc[-10:].mean() if bb_middle.iloc[-10:].mean() > 0 else 1
                if bw_now < bw_10d * 0.8:
                    reasons.append("布林带收窄，可能即将突破")

    # --- Volume ---
    if len(volume) >= 20:
        vol_5 = volume.iloc[-5:].mean()
        vol_20 = volume.iloc[-20:].mean()
        if vol_20 > 0:
            vol_ratio = vol_5 / vol_20
            if vol_ratio > 1.5:
                stars += 1
                reasons.append("成交量显著放大")
            elif vol_ratio < 0.5:
                warnings.append("成交量萎缩，交投清淡")

    # --- Risk adjustment ---
    stop_loss_map = {"conservative": 0.03, "balanced": 0.05, "aggressive": 0.08}
    if risk_style == "conservative":
        stars = max(0, stars - len(warnings) // 2)
    elif risk_style == "aggressive":
        stars = min(5, stars + min(len(warnings), 1))

    stars = max(0, min(stars, 5))

    # --- Action ---
    if stars >= 4:
        direction = "buy"
        confidence = stars / 5.0
    elif stars >= 3:
        direction = "buy" if risk_style != "conservative" else "hold"
        confidence = stars / 5.0
    elif stars <= 1:
        direction = "sell"
        confidence = (5 - stars) / 5.0
    else:
        direction = "hold"
        confidence = 0.5

    action = {
        "direction": direction,
        "stop_loss_pct": stop_loss_map.get(risk_style, 0.05),
        "confidence": round(confidence, 2),
    }

    return stars, reasons + warnings, action
