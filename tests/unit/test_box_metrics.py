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


def test_v4_grid_fields_present():
    """v4 网格指标 + 三段式操作参数都在返回 dict 中，震荡箱体取值合理。"""
    out = compute_box_metrics(_df(_osc()))
    expected = {
        "box_pos250", "box_room", "box_to_mid", "box_cross", "box_avg_run",
        "box_top250", "box_bot250",
        "box_buy1", "box_buy2", "box_buy3", "box_tp1_mid", "box_tp2_top",
        "box_stop", "box_batches",
    }
    assert expected <= set(out.keys())
    # 近250日位置落在 0~1；穿越/单边/箱顶天数非负且震荡箱体穿越>0
    assert 0.0 <= out["box_pos250"] <= 1.0
    assert out["box_cross"] > 0
    assert out["box_avg_run"] > 0
    assert out["box_top250"] >= 0
    assert out["box_bot250"] >= 0


def test_v4_pos250_and_room_exact():
    """pos250 = 现价在近250日箱体中的位置；room = 到箱顶空间，公式逐项对齐。"""
    c = _osc(500)
    out = compute_box_metrics(_df(c))
    c250 = c[-250:]
    top, bot = c250.max(), c250.min()
    close = c[-1]
    assert abs(out["box_pos250"] - (close - bot) / (top - bot)) < 1e-2
    assert abs(out["box_room"] - (top - close) / close * 100) < 1e-2


def test_v4_execution_params():
    """三段式操作参数：三批都在箱底之上，止损=箱底×0.95，分批档数 1 或 3。"""
    c = _osc(500)
    out = compute_box_metrics(_df(c))
    c250 = c[-250:]
    top, bot = c250.max(), c250.min()
    close = c[-1]
    assert abs(out["box_buy1"] - close) < 0.01           # 字段保留 2 位小数
    assert out["box_buy3"] > bot          # 第三批仍高于箱底
    assert abs(out["box_tp2_top"] - top) < 0.01
    assert abs(out["box_stop"] - bot * 0.95) < 0.01
    assert out["box_batches"] in (1, 3)


def test_v4_cross_avg_run_sine():
    """纯正弦震荡反复穿越中轴，穿越次数>10 且单边均长与理论节奏同量级。"""
    out = compute_box_metrics(_df(_osc()))
    assert out["box_cross"] > 10
    assert 1.0 < out["box_avg_run"] < 20.0


def test_v4_top250_uses_box_top_ratio():
    """top250 = 收盘价 ≥ 0.9×箱顶价 的天数（同 v3 touch_top 口径），不是「箱体区间顶部10%」。

    构造 top=10 / bot=5：0.9×top=9.0，而 bot+0.9×span=9.5。中间段收盘 9.3 落在两者之间，
    用来区分两种口径——正确口径计入（≥9.0），区间顶部10%口径不计入（<9.5）。
    """
    c = np.concatenate([np.full(100, 5.0), np.full(100, 9.3), np.full(50, 10.0)])
    out = compute_box_metrics(_df(c))
    assert out["box_top250"] == 150          # 100 天 9.3 + 50 天 10.0，都 ≥ 9.0
    assert out["box_bot250"] == 100          # 100 天 5.0 ≤ 1.1×5.0


def test_v4_short_history_grid_none():
    """历史不足 250 根时，v4 网格字段为 None，但不影响 v3 全周期字段。"""
    out = compute_box_metrics(_df(_osc(n=200)))
    for k in ("box_pos250", "box_room", "box_cross", "box_top250", "box_buy1"):
        assert out[k] is None
    # v3 全周期字段仍可用（200 根足够算斜率/波动率）
    assert out["box_slope"] is not None
