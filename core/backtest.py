"""Simple strategy backtest engine — MA crossover, RSI mean-reversion."""
import pandas as pd
import numpy as np
from utils.indicators import compute_all_indicators


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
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


def run_ma_cross_backtest(kline: pd.DataFrame, ma_fast: int = 5, ma_slow: int = 20) -> dict:
    """MA crossover strategy: buy when fast MA crosses above slow MA, sell on opposite."""
    df = _normalize(kline)
    close = df["close"].values

    fast_ma = pd.Series(close).rolling(ma_fast).mean().values
    slow_ma = pd.Series(close).rolling(ma_slow).mean().values

    trades = []
    position = 0
    cash = 100000
    initial_capital = cash
    equity_curve = [cash]
    buy_price = 0

    for i in range(ma_slow, len(close)):
        if pd.isna(fast_ma[i]) or pd.isna(slow_ma[i]):
            equity_curve.append(cash + position * close[i])
            continue

        prev_fast = fast_ma[i - 1]
        prev_slow = slow_ma[i - 1]
        curr_fast = fast_ma[i]
        curr_slow = slow_ma[i]

        # Golden cross: buy
        if position == 0 and prev_fast <= prev_slow and curr_fast > curr_slow:
            shares = int(cash * 0.95 / close[i] / 100) * 100
            if shares >= 100:
                position = shares
                cash -= shares * close[i]
                buy_price = close[i]
                trades.append({"date": str(df.iloc[i].get("date", i)), "action": "buy", "price": close[i], "shares": shares})

        # Death cross: sell
        elif position > 0 and prev_fast >= prev_slow and curr_fast < curr_slow:
            cash += position * close[i]
            pnl_pct = (close[i] - buy_price) / buy_price * 100 if buy_price > 0 else 0
            trades.append({"date": str(df.iloc[i].get("date", i)), "action": "sell", "price": close[i], "shares": position, "pnl_pct": pnl_pct})
            position = 0
            buy_price = 0

        equity = cash + position * close[i]
        equity_curve.append(equity)

    if position > 0:
        cash += position * close[-1]
        equity_curve[-1] = cash

    return _compute_metrics(initial_capital, equity_curve, trades, f"MA{ma_fast}/MA{ma_slow} 金叉策略")


def run_rsi_mean_reversion_backtest(kline: pd.DataFrame, rsi_low: int = 30, rsi_high: int = 70) -> dict:
    """RSI mean-reversion: buy when RSI oversold, sell when overbought."""
    df = _normalize(kline)
    close = df["close"].values

    ind = compute_all_indicators(df)
    rsi_series = ind.get("rsi", pd.Series())
    if rsi_series.empty or len(rsi_series) < 3:
        return {"error": "无法计算RSI指标"}

    rsi = rsi_series.values

    trades = []
    position = 0
    cash = 100000
    initial_capital = cash
    equity_curve = [cash]

    start = max(0, len(close) - len(rsi))
    for i in range(1, len(close)):
        rsi_idx = i - start
        if rsi_idx < 0 or rsi_idx >= len(rsi) or pd.isna(rsi[rsi_idx]):
            equity_curve.append(cash + position * close[i])
            continue

        curr_rsi = rsi[rsi_idx]
        prev_rsi = rsi[rsi_idx - 1] if rsi_idx > 0 else curr_rsi

        if position == 0 and prev_rsi <= rsi_low and curr_rsi > rsi_low:
            shares = int(cash * 0.95 / close[i] / 100) * 100
            if shares >= 100:
                position = shares
                cash -= shares * close[i]
                trades.append({"date": str(df.iloc[i].get("date", i)), "action": "buy", "price": close[i], "shares": shares})

        elif position > 0 and prev_rsi < rsi_high and curr_rsi >= rsi_high:
            cash += position * close[i]
            pnl = (close[i] - trades[-1]["price"]) / trades[-1]["price"] * 100 if trades and trades[-1]["action"] == "buy" else 0
            trades.append({"date": str(df.iloc[i].get("date", i)), "action": "sell", "price": close[i], "shares": position, "pnl_pct": pnl})
            position = 0

        equity = cash + position * close[i]
        equity_curve.append(equity)

    if position > 0:
        cash += position * close[-1]
        equity_curve[-1] = cash

    return _compute_metrics(initial_capital, equity_curve, trades, f"RSI({rsi_low}/{rsi_high}) 均值回归策略")


def _compute_metrics(initial_capital: float, equity_curve: list, trades: list, strategy_name: str) -> dict:
    equity = np.array(equity_curve)
    final_value = equity[-1]
    total_return = (final_value - initial_capital) / initial_capital * 100

    # Max drawdown
    peak = np.maximum.accumulate(equity)
    drawdowns = (equity - peak) / peak * 100
    max_drawdown = float(np.min(drawdowns))

    # Sharpe ratio (daily, annualized)
    daily_returns = np.diff(equity) / equity[:-1]
    sharpe = float(np.mean(daily_returns) / np.std(daily_returns) * np.sqrt(252)) if len(daily_returns) > 0 and np.std(daily_returns) > 0 else 0

    # Win rate
    sells = [t for t in trades if t["action"] == "sell"]
    wins = [t for t in sells if t.get("pnl_pct", 0) > 0]
    win_rate = len(wins) / len(sells) * 100 if sells else 0

    return {
        "strategy": strategy_name,
        "initial_capital": initial_capital,
        "final_value": final_value,
        "total_return": total_return,
        "max_drawdown": max_drawdown,
        "sharpe": sharpe,
        "total_trades": len(trades),
        "buy_count": sum(1 for t in trades if t["action"] == "buy"),
        "sell_count": sum(1 for t in trades if t["action"] == "sell"),
        "win_rate": win_rate,
        "equity_curve": [float(e) for e in equity],
        "trades": trades,
    }
