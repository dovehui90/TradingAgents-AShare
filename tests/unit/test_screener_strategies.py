from api.schemas import ScreenerFilter
from tradingagents.screener.strategies import STRATEGIES, get_strategy, list_strategies

_ALLOWED = {
    "position_zones": {"overbought", "high", "neutral", "low", "oversold",
                       "low_to_oversold", "oversold_to_low"},
    "gs_signal": {"G", "S", "G_zone", "S_zone"},
    "weekly_gs_signal": {"G", "S", "G_zone", "S_zone"},
    "orbit_status": {"cross_up", "above2", "cross_down", "below2"},
    "decision_status": {"above", "below"},
    "bull_status": {"above", "below"},
    "trend_status": {"to_red", "to_green", "red_hold", "green_hold"},
}


def test_four_strategies_present():
    assert set(STRATEGIES) == {"a", "c", "d", "shallow", "deep", "e"}


def test_each_strategy_has_name_and_description():
    for st in STRATEGIES.values():
        assert st.name and st.description


def test_filters_fields_are_valid():
    for st in STRATEGIES.values():
        f = st.filters
        assert isinstance(f, ScreenerFilter)
        for field, allowed in _ALLOWED.items():
            val = getattr(f, field)
            if val is None:
                continue
            vals = val if isinstance(val, list) else [val]
            for v in vals:
                assert v in allowed, f"{st.key}.{field}={v} 非法"


def test_get_strategy_unknown_returns_none():
    assert get_strategy("zzz") is None


def test_list_strategies_shape():
    ls = list_strategies()
    assert len(ls) == 6
    assert {"key", "name", "description", "filters"} <= set(ls[0])
    assert isinstance(ls[0]["filters"], dict)


def test_deep_shallow_continuous_thresholds():
    """深回踩/浅回踩依赖的连续阈值落地正确（position_index / orbit_dist / radar_wave）。"""
    deep = STRATEGIES["deep"].filters
    assert deep.weekly_gs_signal == "S_zone"
    assert deep.gs_signal == "S_zone"
    assert deep.orbit_status == ["below2"]
    assert deep.position_index_max == 10
    assert deep.radar_wave_max == 0.45

    shallow = STRATEGIES["shallow"].filters
    assert shallow.weekly_gs_signal == "G_zone"
    assert shallow.position_index_min == 10
    assert shallow.position_index_max == 50
    assert shallow.orbit_dist_min == -3
    assert shallow.orbit_dist_max == 0


def test_a_position_index_floor_30():
    """A 策略 position 下界抬到 30（连续区间替代离散 low/neutral），其余新鲜信号签名不变。"""
    a = STRATEGIES["a"].filters
    assert a.weekly_gs_signal == "G_zone"
    assert a.gs_signal == "G"
    assert a.trend_status == "to_red"
    assert a.orbit_status == ["above2"]
    # 连续 position_index 下界 30（等价 20~60 的 low+neutral，抬下界防深跌）
    assert a.position_index_min == 30
    assert a.position_index_max == 60
    # 不再用离散 position_zones
    assert a.position_zones is None


def test_e_box_pool_filters():
    """E 策略=箱体震荡股池（附件 v3 口径 14 指标 + v4 网格纪律宽口径），不做全周期箱内位置硬过滤。"""
    e = STRATEGIES["e"].filters
    # 中轴斜率 -8~+25%（横盘/缓升）
    assert e.box_slope_min == -8
    assert e.box_slope_max == 25
    # 趋势强度 R² ≤0.5（越震荡越低）
    assert e.box_r2_max == 0.50
    # 箱体宽度 1.5~3.5 倍
    assert e.box_ratio_min == 1.5
    assert e.box_ratio_max == 3.5
    # 年化波动率 45~85%（波动要大）
    assert e.box_vol_min == 45
    assert e.box_vol_max == 85
    # 最大回撤 -65~-30%（深但有界）
    assert e.box_mdd_min == -65
    assert e.box_mdd_max == -30
    # MA250 上方占比 15~75%
    assert e.box_above250_min == 15
    assert e.box_above250_max == 75
    # 底部抬高 ≥1.04（近期底不创新低）
    assert e.box_lift_min == 1.04
    # 箱顶/箱底各触及 ≥3 次
    assert e.box_touch_min == 3
    # 流动性 ≥0.8 亿
    assert e.box_amt60_min == 0.8
    # 近端三重：s120≥-12 / dd4≥-36 / negr≤38
    assert e.box_s120_min == -12
    assert e.box_dd4_min == -36
    assert e.box_negr_max == 38
    # 低点重心比 ≥0.93（底部不下移）
    assert e.box_low_center_min == 0.93
    # 全周期箱内位置只展示/排序，不做硬过滤
    assert e.box_position_min is None
    assert e.box_position_max is None
    # v4 网格纪律（宽口径）：近250日位置 0.08~0.55、到顶≥20%、穿越≥8、单边≤20天、箱顶触及≥5天
    assert e.box_pos250_min == 0.08
    assert e.box_pos250_max == 0.55
    assert e.box_room_min == 20.0
    assert e.box_cross_min == 8
    assert e.box_avg_run_max == 20.0
    assert e.box_top250_min == 5
