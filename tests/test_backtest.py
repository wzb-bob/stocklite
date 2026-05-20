import pandas as pd
import numpy as np
from core.backtest import run_ma_cross_backtest, run_rsi_mean_reversion_backtest


def make_trending_kline(direction="up", periods=200):
    np.random.seed(42)
    dates = pd.date_range("2024-01-01", periods=periods, freq="B")
    drift = 0.3 if direction == "up" else -0.3
    close = 100 + np.cumsum(np.random.randn(periods) * 0.5 + drift)
    close = np.maximum(close, 10)
    return pd.DataFrame({
        "date": dates, "open": close - 0.5, "high": close + 1,
        "low": close - 1, "close": close,
        "volume": np.random.randint(1e6, 5e6, periods),
    })


def test_ma_cross_returns_required_keys():
    df = make_trending_kline("up")
    result = run_ma_cross_backtest(df)
    for key in ["strategy", "initial_capital", "final_value", "total_return",
                "max_drawdown", "sharpe", "total_trades", "win_rate", "equity_curve", "trades"]:
        assert key in result, f"Missing key: {key}"


def test_ma_cross_equity_curve_length():
    df = make_trending_kline("up")
    result = run_ma_cross_backtest(df)
    assert len(result["equity_curve"]) > 0


def test_ma_cross_initial_capital():
    df = make_trending_kline("up")
    result = run_ma_cross_backtest(df)
    assert result["initial_capital"] == 100000


def test_ma_cross_drawdown_is_negative_or_zero():
    df = make_trending_kline("up")
    result = run_ma_cross_backtest(df)
    assert result["max_drawdown"] <= 0


def test_rsi_mean_reversion_returns_required_keys():
    df = make_trending_kline("up", periods=200)
    result = run_rsi_mean_reversion_backtest(df)
    if "error" in result:
        return
    for key in ["strategy", "initial_capital", "total_return", "max_drawdown",
                "sharpe", "equity_curve"]:
        assert key in result, f"Missing key: {key}"


def test_ma_cross_with_chinese_columns():
    np.random.seed(1)
    dates = pd.date_range("2024-06-01", periods=150, freq="B")
    close = 50 + np.cumsum(np.random.randn(150) * 0.4 + 0.15)
    df = pd.DataFrame({
        "日期": dates, "开盘": close - 0.3, "最高": close + 0.8,
        "最低": close - 0.8, "收盘": close, "成交量": np.random.randint(5e5, 3e6, 150),
    })
    result = run_ma_cross_backtest(df)
    assert "error" not in result
    assert result["initial_capital"] == 100000


def test_ma_cross_total_return_is_finite():
    df = make_trending_kline("up")
    result = run_ma_cross_backtest(df)
    assert np.isfinite(result["total_return"])


def test_rsi_mean_reversion_max_drawdown_valid():
    df = make_trending_kline("down", periods=200)
    result = run_rsi_mean_reversion_backtest(df)
    if "error" not in result:
        assert result["max_drawdown"] <= 0
