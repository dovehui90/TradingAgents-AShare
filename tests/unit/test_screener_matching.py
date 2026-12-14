# tests/unit/test_screener_matching.py
from api.schemas import ScreenerFilter
from tradingagents.screener.matching import match_screener_filters


def test_match_all_dimensions():
    item = {
        "position_zone": "low", "position_transition": None,
        "gs_status": "G", "weekly_gs_status": "G_zone",
        "orbit_status": "cross_up", "decision_status": "above",
        "bull_status": "above", "trend_status": "to_red",
        "radar_wave": 1.5,
    }
    f = ScreenerFilter(position_zones=["low"], gs_signal="G",
                       weekly_gs_signal="G_zone", orbit_status=["cross_up"],
                       decision_status="above", bull_status="above",
                       trend_status="to_red", radar_wave_min=0.5, radar_wave_max=2.0)
    assert match_screener_filters(item, f) is True


def test_position_transition_hits():
    item = {"position_zone": "low", "position_transition": "oversold_to_low"}
    assert match_screener_filters(item, ScreenerFilter(position_zones=["oversold_to_low"])) is True


def test_radar_range_excludes_none():
    assert match_screener_filters({"radar_wave": None}, ScreenerFilter(radar_wave_min=0.5)) is False


def test_empty_filter_matches_anything():
    assert match_screener_filters({"anything": 1}, ScreenerFilter()) is True


def test_gs_zone_expansion():
    assert match_screener_filters({"gs_status": "G"}, ScreenerFilter(gs_signal="G_zone")) is True
    assert match_screener_filters({"gs_status": "G_zone"}, ScreenerFilter(gs_signal="G_zone")) is True
    assert match_screener_filters({"gs_status": "S"}, ScreenerFilter(gs_signal="G_zone")) is False


def test_weekly_gs_zone_expansion():
    assert match_screener_filters({"weekly_gs_status": "G"}, ScreenerFilter(weekly_gs_signal="G_zone")) is True
    assert match_screener_filters({"weekly_gs_status": "G_zone"}, ScreenerFilter(weekly_gs_signal="G_zone")) is True
    assert match_screener_filters({"weekly_gs_status": "S_zone"}, ScreenerFilter(weekly_gs_signal="G_zone")) is False


def test_position_index_range():
    assert match_screener_filters({"position_index": 8.0}, ScreenerFilter(position_index_max=10)) is True
    assert match_screener_filters({"position_index": 15.0}, ScreenerFilter(position_index_max=10)) is False
    assert match_screener_filters({"position_index": None}, ScreenerFilter(position_index_max=10)) is False
    assert match_screener_filters({"position_index": 30.0}, ScreenerFilter(position_index_min=10, position_index_max=50)) is True


def test_orbit_dist_range():
    assert match_screener_filters({"orbit_dist": -1.5}, ScreenerFilter(orbit_dist_min=-3, orbit_dist_max=0)) is True
    assert match_screener_filters({"orbit_dist": -5.0}, ScreenerFilter(orbit_dist_min=-3, orbit_dist_max=0)) is False
    assert match_screener_filters({"orbit_dist": None}, ScreenerFilter(orbit_dist_min=-3)) is False


def test_box_slope_range():
    assert match_screener_filters({"box_slope": 0.0}, ScreenerFilter(box_slope_min=-8, box_slope_max=25)) is True
    assert match_screener_filters({"box_slope": 30.0}, ScreenerFilter(box_slope_max=25)) is False
    assert match_screener_filters({"box_slope": -10.0}, ScreenerFilter(box_slope_min=-8)) is False
    assert match_screener_filters({"box_slope": None}, ScreenerFilter(box_slope_min=-8)) is False


def test_box_r2_max():
    assert match_screener_filters({"box_r2": 0.2}, ScreenerFilter(box_r2_max=0.5)) is True
    assert match_screener_filters({"box_r2": 0.8}, ScreenerFilter(box_r2_max=0.5)) is False
    assert match_screener_filters({"box_r2": None}, ScreenerFilter(box_r2_max=0.5)) is False


def test_box_ratio_range():
    assert match_screener_filters({"box_ratio": 2.0}, ScreenerFilter(box_ratio_min=1.5, box_ratio_max=3.5)) is True
    assert match_screener_filters({"box_ratio": 4.0}, ScreenerFilter(box_ratio_max=3.5)) is False
    assert match_screener_filters({"box_ratio": 1.2}, ScreenerFilter(box_ratio_min=1.5)) is False


def test_box_vol_range():
    assert match_screener_filters({"box_vol": 60.0}, ScreenerFilter(box_vol_min=45, box_vol_max=85)) is True
    assert match_screener_filters({"box_vol": 90.0}, ScreenerFilter(box_vol_max=85)) is False
    assert match_screener_filters({"box_vol": 30.0}, ScreenerFilter(box_vol_min=45)) is False


def test_box_mdd_range():
    assert match_screener_filters({"box_mdd": -50.0}, ScreenerFilter(box_mdd_min=-65, box_mdd_max=-30)) is True
    assert match_screener_filters({"box_mdd": -20.0}, ScreenerFilter(box_mdd_max=-30)) is False
    assert match_screener_filters({"box_mdd": -70.0}, ScreenerFilter(box_mdd_min=-65)) is False


def test_box_above250_range():
    assert match_screener_filters({"box_above250": 40.0}, ScreenerFilter(box_above250_min=15, box_above250_max=75)) is True
    assert match_screener_filters({"box_above250": 90.0}, ScreenerFilter(box_above250_max=75)) is False
    assert match_screener_filters({"box_above250": 5.0}, ScreenerFilter(box_above250_min=15)) is False


def test_box_lift_min():
    assert match_screener_filters({"box_lift": 1.10}, ScreenerFilter(box_lift_min=1.04)) is True
    assert match_screener_filters({"box_lift": 1.00}, ScreenerFilter(box_lift_min=1.04)) is False
    assert match_screener_filters({"box_lift": None}, ScreenerFilter(box_lift_min=1.04)) is False


def test_box_touch_min():
    f = ScreenerFilter(box_touch_min=3)
    assert match_screener_filters({"box_touch_top": 5, "box_touch_bot": 6}, f) is True
    # 箱底触及不足 → 拒
    assert match_screener_filters({"box_touch_top": 5, "box_touch_bot": 1}, f) is False
    # 缺失 → 拒
    assert match_screener_filters({"box_touch_top": 5}, f) is False


def test_box_amt60_min():
    assert match_screener_filters({"box_amt60": 2.0}, ScreenerFilter(box_amt60_min=0.8)) is True
    assert match_screener_filters({"box_amt60": 0.3}, ScreenerFilter(box_amt60_min=0.8)) is False


def test_box_s120_min():
    assert match_screener_filters({"box_s120": 0.0}, ScreenerFilter(box_s120_min=-12)) is True
    assert match_screener_filters({"box_s120": -20.0}, ScreenerFilter(box_s120_min=-12)) is False


def test_box_dd4_min():
    assert match_screener_filters({"box_dd4": -30.0}, ScreenerFilter(box_dd4_min=-36)) is True
    assert match_screener_filters({"box_dd4": -45.0}, ScreenerFilter(box_dd4_min=-36)) is False


def test_box_negr_max():
    assert match_screener_filters({"box_negr": 20.0}, ScreenerFilter(box_negr_max=38)) is True
    assert match_screener_filters({"box_negr": 60.0}, ScreenerFilter(box_negr_max=38)) is False


def test_box_low_center_min():
    assert match_screener_filters({"box_low_center": 1.00}, ScreenerFilter(box_low_center_min=0.93)) is True
    assert match_screener_filters({"box_low_center": 0.80}, ScreenerFilter(box_low_center_min=0.93)) is False
    assert match_screener_filters({"box_low_center": None}, ScreenerFilter(box_low_center_min=0.93)) is False


def test_box_position_range():
    assert match_screener_filters({"box_position": 15.0}, ScreenerFilter(box_position_max=25)) is True
    assert match_screener_filters({"box_position": 60.0}, ScreenerFilter(box_position_max=25)) is False
    assert match_screener_filters({"box_position": None}, ScreenerFilter(box_position_max=25)) is False


def test_box_pool_matches_combined():
    """箱体股池策略：14 指标 v3 口径全命中；单边下跌/底部下移票被拒。"""
    f = ScreenerFilter(
        box_slope_min=-8, box_slope_max=25, box_r2_max=0.5,
        box_ratio_min=1.5, box_ratio_max=3.5, box_vol_min=45, box_vol_max=85,
        box_mdd_min=-65, box_mdd_max=-30, box_above250_min=15, box_above250_max=75,
        box_lift_min=1.04, box_touch_min=3, box_amt60_min=0.8,
        box_s120_min=-12, box_dd4_min=-36, box_negr_max=38, box_low_center_min=0.93,
    )
    good = {"box_slope": 5.0, "box_r2": 0.2, "box_ratio": 2.2, "box_vol": 60.0,
            "box_mdd": -45.0, "box_above250": 40.0, "box_lift": 1.10,
            "box_touch_top": 6, "box_touch_bot": 5, "box_amt60": 1.5,
            "box_s120": 0.0, "box_dd4": -30.0, "box_negr": 20.0,
            "box_low_center": 1.05, "box_position": 58.0}
    assert match_screener_filters(good, f) is True
    # 底部下移（low_center 低）→ 拒
    assert match_screener_filters({**good, "box_low_center": 0.80}, f) is False
    # 近端单边下跌（s120/negr 超标）→ 拒
    assert match_screener_filters({**good, "box_s120": -20.0}, f) is False
    assert match_screener_filters({**good, "box_negr": 55.0}, f) is False


def test_box_pos250_range():
    assert match_screener_filters({"box_pos250": 0.30}, ScreenerFilter(box_pos250_min=0.08, box_pos250_max=0.55)) is True
    assert match_screener_filters({"box_pos250": 0.70}, ScreenerFilter(box_pos250_max=0.55)) is False
    assert match_screener_filters({"box_pos250": 0.03}, ScreenerFilter(box_pos250_min=0.08)) is False
    assert match_screener_filters({"box_pos250": None}, ScreenerFilter(box_pos250_min=0.08)) is False


def test_box_room_min():
    assert match_screener_filters({"box_room": 30.0}, ScreenerFilter(box_room_min=20)) is True
    assert match_screener_filters({"box_room": 10.0}, ScreenerFilter(box_room_min=20)) is False
    assert match_screener_filters({"box_room": None}, ScreenerFilter(box_room_min=20)) is False


def test_box_cross_min():
    assert match_screener_filters({"box_cross": 10}, ScreenerFilter(box_cross_min=8)) is True
    assert match_screener_filters({"box_cross": 5}, ScreenerFilter(box_cross_min=8)) is False
    assert match_screener_filters({"box_cross": None}, ScreenerFilter(box_cross_min=8)) is False


def test_box_avg_run_max():
    assert match_screener_filters({"box_avg_run": 12.0}, ScreenerFilter(box_avg_run_max=20)) is True
    assert match_screener_filters({"box_avg_run": 25.0}, ScreenerFilter(box_avg_run_max=20)) is False
    assert match_screener_filters({"box_avg_run": None}, ScreenerFilter(box_avg_run_max=20)) is False


def test_box_top250_min():
    assert match_screener_filters({"box_top250": 7}, ScreenerFilter(box_top250_min=5)) is True
    assert match_screener_filters({"box_top250": 3}, ScreenerFilter(box_top250_min=5)) is False
    assert match_screener_filters({"box_top250": None}, ScreenerFilter(box_top250_min=5)) is False


def test_box_pool_v4_grid():
    """v4 = v3 14 条 + 4 条网格纪律：孤峰箱顶（top250 低）/ 追高（pos250 高）被拒。"""
    f = ScreenerFilter(
        box_pos250_min=0.08, box_pos250_max=0.55, box_room_min=20.0,
        box_cross_min=8, box_avg_run_max=20.0, box_top250_min=5,
    )
    good = {"box_pos250": 0.27, "box_room": 38.7, "box_cross": 40,
            "box_avg_run": 6.1, "box_top250": 18}
    assert match_screener_filters(good, f) is True
    # 箱顶孤峰（top250 仅 3 天）→ 拒
    assert match_screener_filters({**good, "box_top250": 3}, f) is False
    # 追高（pos250 0.7 已在箱体上半部）→ 拒
    assert match_screener_filters({**good, "box_pos250": 0.70}, f) is False
    # 节奏太慢（单边均长 25 天）→ 拒
    assert match_screener_filters({**good, "box_avg_run": 25.0}, f) is False
