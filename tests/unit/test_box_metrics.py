# tests/unit/test_box_metrics.py
import numpy as np
import pandas as pd

from tradingagents.indicators.box import compute_box_metrics


def _df(close, high=None, low=None, amount=None):
    close = np.asarray(close, dtype=float)
    n = len(close)
    high = np.asarray(high, dtype=float) if high is not None else close.copy()
    low = np.asarray(low, dtype=float) if low is not None else close.copy()
    amount = np.asarray(amount, dtype=float) if amount is not None else np.full(n, 1e5)
    return pd.DataFrame({"close": close, "high": high, "low": low, "amount": amount})


def _osc(n=500):
    """来回震荡的箱体：中枢 10、振幅 2。"""
    t = np.arange(n)
    return 10 + 2 * np.sin(t / 4)


def _choppy_decline(n=500):
    """震荡式单边下跌：中枢从 20 跌到 10，叠加震荡。"""
    t = np.arange(n)
    return 20 - 0.02 * t + 2.0 * np.sin(t / 4)


def test_returns_all_v3_fields():
    out = compute_box_metrics(_df(_osc()))
    expected = {
        "box_slope", "box_r2", "box_ratio", "box_vol", "box_mdd", "box_above250",
        "box_lift", "box_touch_top", "box_touch_bot", "box_amt60", "box_s120",
        "box_dd4", "box_negr", "box_low_center", "box_position",
    }
    assert expected <= set(out.keys())
    # 快照语义：返回 dict（非逐日滚动 DataFrame）
    assert isinstance(out, dict)
    # 震荡箱体的中轴斜率应接近 0、R² 低、箱内位置落在 0~100
    assert abs(out["box_slope"]) < 15
    assert out["box_r2"] < 0.5
    assert 0.0 <= out["box_position"] <= 100.0


def test_trend_vs_oscillation_slope_r2():
    """单边趋势：中轴斜率大 + R² 高；来回震荡：斜率≈0 + R² 低。"""
    trend = compute_box_metrics(_df(np.linspace(10, 20, 500)))
    osc = compute_box_metrics(_df(_osc()))
    # 单边上涨年化斜率远超箱体上界 25
    assert trend["box_slope"] > 25
    assert trend["box_r2"] > 0.9
    # 震荡票斜率贴近中轴、R² 低（越震荡越低）
    assert abs(osc["box_slope"]) < trend["box_slope"]
    assert osc["box_r2"] < 0.3


def test_ratio_hi_lo():
    """箱体宽度 ratio = 收盘价 hi/lo（同附件口径，用 close 而非 high/low 列）。"""
    c = _osc()
    out = compute_box_metrics(_df(c))
    assert abs(out["box_ratio"] - c.max() / c.min()) < 0.1


def test_low_center_declining_vs_box():
    """低点重心比：震荡式单边下跌 <1（底部下移），横盘箱体 ≈1（底部不下移）。"""
    decl = compute_box_metrics(_df(_choppy_decline()))
    box = compute_box_metrics(_df(_osc()))
    assert decl["box_low_center"] < 0.95          # 底部持续下移
    assert box["box_low_center"] > 0.95           # 底部抬住/走平


def test_negr_and_s120_declining():
    """单边下跌占比 negr 高、近端斜率 s120 明显为负；震荡箱体 negr 低。"""
    decl = compute_box_metrics(_df(_choppy_decline()))
    box = compute_box_metrics(_df(_osc()))
    assert decl["box_negr"] > 50                  # 多数窗口斜率 < -15%
    assert decl["box_s120"] < -12                 # 近 120 日仍在跌
    assert box["box_negr"] < 20


def test_mdd_declining_deep():
    """单边下跌最大回撤深（负值更负），箱体回撤有界。"""
    decl = compute_box_metrics(_df(_choppy_decline()))
    box = compute_box_metrics(_df(_osc()))
    assert decl["box_mdd"] < box["box_mdd"]


def test_amt60_unit():
    """成交额归一：tushare 千元口径直接 /1e5；东财「元」口径(volume 股)自动归一到千元。"""
    n = 500
    c = _osc(n)
    # tushare 口径：amount 千元（无 volume 列）→ 亿元 = 千元/1e5
    out = compute_box_metrics(_df(c, amount=np.full(n, 2e5)))
    assert abs(out["box_amt60"] - 2.0) < 1e-6

    # 东财口径：volume 股 / amount 元 → 比值≈1，应归一到千元，amt60 仍得亿元
    vol_gu = np.full(n, 1_000_000.0)          # 100 万股
    amt_yuan = vol_gu * c                        # 元
    df2 = pd.DataFrame({"close": c, "high": c, "low": c, "amount": amt_yuan, "volume": vol_gu})
    out2 = compute_box_metrics(df2)
    expected = float(vol_gu[0] * c.mean()) / 1e8   # 元 → 亿
    assert abs(out2["box_amt60"] - expected) < 1e-3


def test_short_data_returns_none():
    """数据不足（<2 根）返回全 None。"""
    out = compute_box_metrics(_df([10.0]))
    for k in ("box_slope", "box_r2", "box_position", "box_low_center"):
        assert out[k] is None
