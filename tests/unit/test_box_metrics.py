# tests/unit/test_box_metrics.py
import numpy as np
import pandas as pd

from tradingagents.indicators.box import compute_box_metrics


def _df(close, high=None, low=None):
    close = np.asarray(close, dtype=float)
    high = np.asarray(high, dtype=float) if high is not None else close.copy()
    low = np.asarray(low, dtype=float) if low is not None else close.copy()
    return pd.DataFrame({"close": close, "high": high, "low": low})


def test_amplitude_and_position_window_480():
    """480 日箱体：high=12 low=8 恒定 → 振幅 50%；箱内位置 0~100。"""
    n = 500
    t = np.linspace(0, 2 * np.pi, n)
    close = 10 + 2 * np.sin(t)
    df = _df(close, high=np.full(n, 12.0), low=np.full(n, 8.0))
    out = compute_box_metrics(df, window=480)

    # 前 479 天无值（窗口不足），最后一天有值
    assert np.isnan(out["box_amplitude"].iloc[478])
    last = out.iloc[-1]
    assert not np.isnan(last["box_amplitude"])
    assert abs(last["box_amplitude"] - 50.0) < 0.5
    assert 0.0 <= last["box_position"] <= 100.0


def test_position_at_extremes():
    """close 恰好在箱底 → 位置≈0；恰好在箱顶 → 位置≈100。"""
    n = 500
    high = np.full(n, 10.0)
    low = np.full(n, 5.0)
    at_bottom = _df(np.full(n, 5.0), high, low)
    at_top = _df(np.full(n, 10.0), high, low)
    assert abs(compute_box_metrics(at_bottom, 480).iloc[-1]["box_position"]) < 1e-6
    assert abs(compute_box_metrics(at_top, 480).iloc[-1]["box_position"] - 100.0) < 1e-6


def test_efficiency_trend_vs_oscillation():
    """单调趋势效率≈1，来回震荡效率低（横盘判据）。"""
    trend = _df(np.linspace(10, 20, 500))
    osc = _df(10 + np.sin(np.linspace(0, 30, 500)))
    eff_trend = compute_box_metrics(trend, 480).iloc[-1]["box_efficiency"]
    eff_osc = compute_box_metrics(osc, 480).iloc[-1]["box_efficiency"]
    assert eff_trend > 0.9
    assert eff_osc < eff_trend


def test_no_lookahead():
    """追加未来数据不改变历史值（红线：无未来函数）。"""
    rng = np.random.default_rng(42)
    n = 600
    close = 10 + np.cumsum(rng.normal(0, 0.3, n))
    high = close + 0.3
    low = close - 0.3
    df = _df(close, high, low)

    out_full = compute_box_metrics(df, 480)
    out_short = compute_box_metrics(df.iloc[:500], 480)

    idx = 490  # 窗口 [10..490]，两边数据完全一致
    for col in ("box_amplitude", "box_efficiency", "box_position"):
        assert out_full[col].iloc[idx] == out_short[col].iloc[idx], col
