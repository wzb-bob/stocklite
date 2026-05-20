# tests/test_signals.py
import pandas as pd
import numpy as np
from core.signals import compute_signal_stars, interpret_signal


def make_bullish_kline():
    np.random.seed(1)
    dates = pd.date_range("2025-01-01", periods=120, freq="B")
    close = 50 + np.cumsum(np.random.randn(120) * 0.5 + 0.3)
    return pd.DataFrame({
        "date": dates, "open": close - np.random.randn(120) * 0.5,
        "high": close + abs(np.random.randn(120)),
        "low": close - abs(np.random.randn(120)),
        "close": close, "volume": np.random.randint(1000000, 5000000, 120),
    })


def test_compute_signal_stars_range():
    df = make_bullish_kline()
    stars = compute_signal_stars(df, "balanced")
    assert 0 <= stars <= 5


def test_interpret_signal_returns_reasons():
    df = make_bullish_kline()
    stars, reasons, action = interpret_signal(df, "balanced")
    assert isinstance(stars, int)
    assert len(reasons) > 0
    assert "direction" in action
    assert "stop_loss_pct" in action


def test_empty_data():
    assert compute_signal_stars(pd.DataFrame(), "balanced") == 0
