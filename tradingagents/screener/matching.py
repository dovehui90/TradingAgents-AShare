# tradingagents/screener/matching.py
"""选股神器筛选匹配器（纯函数）。

从 api/main.py 抽取，供生产接口与离线回测共用同一套匹配语义，
避免回测与生产因各自实现而漂移。
"""
from api.schemas import ScreenerFilter


def match_screener_filters(item: dict, f: ScreenerFilter) -> bool:
    """Check if a single stock result matches all non-empty filter conditions."""
    # Position zones (multi-select OR; 静态档位或单日转变命中任一即通过)
    if f.position_zones:
        pz = item.get("position_zone")
        pt = item.get("position_transition")
        if pz not in f.position_zones and pt not in f.position_zones:
            return False

    # GS signal（G_zone/S_zone 区间展开，与前端 matchFilter 一致）
    if f.gs_signal:
        gs = item.get("gs_status", "")
        if f.gs_signal == "G_zone":
            if gs != "G" and gs != "G_zone":
                return False
        elif f.gs_signal == "S_zone":
            if gs != "S" and gs != "S_zone":
                return False
        elif gs != f.gs_signal:
            return False

    # Weekly GS signal（同上区间展开）
    if f.weekly_gs_signal:
        wgs = item.get("weekly_gs_status", "")
        if f.weekly_gs_signal == "G_zone":
            if wgs != "G" and wgs != "G_zone":
                return False
        elif f.weekly_gs_signal == "S_zone":
            if wgs != "S" and wgs != "S_zone":
                return False
        elif wgs != f.weekly_gs_signal:
            return False

    # Orbit status (multi-select OR)
    if f.orbit_status:
        os_ = item.get("orbit_status", "")
        if os_ not in f.orbit_status:
            return False

    # Decision line
    if f.decision_status:
        if item.get("decision_status") != f.decision_status:
            return False

    # Bull line
    if f.bull_status:
        if item.get("bull_status") != f.bull_status:
            return False

    # Trend
    if f.trend_status:
        if item.get("trend_status") != f.trend_status:
            return False

    # Radar wave range
    rw = item.get("radar_wave")
    if f.radar_wave_min is not None and (rw is None or rw < f.radar_wave_min):
        return False
    if f.radar_wave_max is not None and (rw is None or rw > f.radar_wave_max):
        return False

    # Position index range（连续 0-100）
    pi = item.get("position_index")
    if f.position_index_min is not None and (pi is None or pi < f.position_index_min):
        return False
    if f.position_index_max is not None and (pi is None or pi > f.position_index_max):
        return False

    # Orbit distance range（连续 %，负=贴线下方）
    od = item.get("orbit_dist")
    if f.orbit_dist_min is not None and (od is None or od < f.orbit_dist_min):
        return False
    if f.orbit_dist_max is not None and (od is None or od > f.orbit_dist_max):
        return False

    # Box amplitude range（480日箱体振幅%）
    ba = item.get("box_amplitude")
    if f.box_amplitude_min is not None and (ba is None or ba < f.box_amplitude_min):
        return False
    if f.box_amplitude_max is not None and (ba is None or ba > f.box_amplitude_max):
        return False

    # Box efficiency（Kaufman 效率比，0~1，横盘判据）
    be = item.get("box_efficiency")
    if f.box_efficiency_max is not None and (be is None or be > f.box_efficiency_max):
        return False

    # Box position range（箱内位置 0~100）
    bp = item.get("box_position")
    if f.box_position_min is not None and (bp is None or bp < f.box_position_min):
        return False
    if f.box_position_max is not None and (bp is None or bp > f.box_position_max):
        return False

    return True
