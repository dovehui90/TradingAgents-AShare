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

    # ── 箱体震荡（附件 yangdang_screener.py v3 口径，14 指标）──
    # 中轴斜率（对数回归年化 %，横盘/缓升区间）
    bs = item.get("box_slope")
    if f.box_slope_min is not None and (bs is None or bs < f.box_slope_min):
        return False
    if f.box_slope_max is not None and (bs is None or bs > f.box_slope_max):
        return False

    # 趋势强度 R²（越低越震荡）
    br2 = item.get("box_r2")
    if f.box_r2_max is not None and (br2 is None or br2 > f.box_r2_max):
        return False

    # 箱体宽度 hi/lo
    br = item.get("box_ratio")
    if f.box_ratio_min is not None and (br is None or br < f.box_ratio_min):
        return False
    if f.box_ratio_max is not None and (br is None or br > f.box_ratio_max):
        return False

    # 年化波动率 %
    bv = item.get("box_vol")
    if f.box_vol_min is not None and (bv is None or bv < f.box_vol_min):
        return False
    if f.box_vol_max is not None and (bv is None or bv > f.box_vol_max):
        return False

    # 最大回撤 %（负值）
    bm = item.get("box_mdd")
    if f.box_mdd_min is not None and (bm is None or bm < f.box_mdd_min):
        return False
    if f.box_mdd_max is not None and (bm is None or bm > f.box_mdd_max):
        return False

    # MA250 上方占比 %
    ba250 = item.get("box_above250")
    if f.box_above250_min is not None and (ba250 is None or ba250 < f.box_above250_min):
        return False
    if f.box_above250_max is not None and (ba250 is None or ba250 > f.box_above250_max):
        return False

    # 底部抬高（近120日低÷全段低，≥1.04 表底部不创新低）
    bl = item.get("box_lift")
    if f.box_lift_min is not None and (bl is None or bl < f.box_lift_min):
        return False

    # 箱顶/箱底触及次数（上下沿反复摸）
    btop = item.get("box_touch_top")
    bbot = item.get("box_touch_bot")
    if f.box_touch_min is not None and (
        btop is None or btop < f.box_touch_min or bbot is None or bbot < f.box_touch_min
    ):
        return False

    # 流动性：近60日均成交额（亿）
    bamt = item.get("box_amt60")
    if f.box_amt60_min is not None and (bamt is None or bamt < f.box_amt60_min):
        return False

    # 近端三重：近120日斜率 / 回撤 / 单边下跌占比
    bs120 = item.get("box_s120")
    if f.box_s120_min is not None and (bs120 is None or bs120 < f.box_s120_min):
        return False

    bdd4 = item.get("box_dd4")
    if f.box_dd4_min is not None and (bdd4 is None or bdd4 < f.box_dd4_min):
        return False

    bn = item.get("box_negr")
    if f.box_negr_max is not None and (bn is None or bn > f.box_negr_max):
        return False

    # 低点重心比（底部不下移）
    blc = item.get("box_low_center")
    if f.box_low_center_min is not None and (blc is None or blc < f.box_low_center_min):
        return False

    # Box position range（箱内位置 0~100）
    bp = item.get("box_position")
    if f.box_position_min is not None and (bp is None or bp < f.box_position_min):
        return False
    if f.box_position_max is not None and (bp is None or bp > f.box_position_max):
        return False

    # ── v4 网格纪律（近 250 交易日箱体）──
    # 箱内位置 0~1（不在上半部追高；低于下界往往是破位前夜）
    bp250 = item.get("box_pos250")
    if f.box_pos250_min is not None and (bp250 is None or bp250 < f.box_pos250_min):
        return False
    if f.box_pos250_max is not None and (bp250 is None or bp250 > f.box_pos250_max):
        return False

    # 到箱顶上行空间（上方要有肉）
    broom = item.get("box_room")
    if f.box_room_min is not None and (broom is None or broom < f.box_room_min):
        return False

    # 中轴穿越次数（箱体边界反复验证）
    bcross = item.get("box_cross")
    if f.box_cross_min is not None and (bcross is None or bcross < f.box_cross_min):
        return False

    # 单边平均持续天数（震荡节奏够快）
    brun = item.get("box_avg_run")
    if f.box_avg_run_max is not None and (brun is None or brun > f.box_avg_run_max):
        return False

    # 箱顶 90% 以上天数（箱顶是真实阻力位，不是孤峰）
    btop250 = item.get("box_top250")
    if f.box_top250_min is not None and (btop250 is None or btop250 < f.box_top250_min):
        return False

    return True
