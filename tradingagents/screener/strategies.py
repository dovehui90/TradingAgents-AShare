# tradingagents/screener/strategies.py
"""选股神器「一键策略」注册表。

6 个策略的指标参数由 scripts/backtest_strategies.py 离线回测调优后写死。
这里的 filters 只用信号维度字段（日期/市值由用户在前端单独选），
字段取值必须落在 match_screener_filters 支持范围内（见单测校验）。

回测结论（4203 只股票 / 215 个交易日，持有 1/3/5/10 日胜率）：
- 周线多头（weekly_gs_signal=G_zone）是核心 edge（去掉直接崩）。
- 最佳持有期 1-3 日，随持有期拉长胜率单调衰减（短线择时信号）。
- 关键发现：站上轨道线（above2）后低吸强于当天突破（cross_up）；
  其中「决策线下方」decision_status=below 是极早期底部启动点，胜率最高但样本少。
- 回踩两条签名（连续 position_index / orbit_dist 调优）：
  浅回踩（周线多头 + pos10~50 + od-3~0）正期望；深回踩（周线空头超卖接飞刀）负期望。
- A 策略 position 下界从 20 抬到 30（连续 position_index 30~60）：
  3/5/10 日胜率 +0.3~0.5pt、均收益同升，剔掉 pos20~30 易破位票，改善落在长持有期。
  注意：A/C/D 依赖「当天金叉/翻红/上穿」等新鲜信号，日度命中稀疏（0~几只），属正常。
"""
from dataclasses import dataclass

from api.schemas import ScreenerFilter


@dataclass(frozen=True)
class Strategy:
    key: str
    name: str
    description: str
    filters: ScreenerFilter


STRATEGIES: dict[str, Strategy] = {
    "a": Strategy(
        key="a",
        name="站上轨道线后低吸（周线多头内）",
        description="周线多头 + 日线金叉 + 站上轨道线后回踩低位低吸（位置下界抬到30防深跌），不去追突破当天。全市场回测1/3/5/10日胜率62.5%/70.1%/61.2%/50.9%，短线1-3日最佳",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone", gs_signal="G", trend_status="to_red",
            position_index_min=30, position_index_max=60, orbit_status=["above2"],
        ),
    ),
    "shallow": Strategy(
        key="shallow",
        name="浅回踩（周线多头贴线低吸）",
        description="周线多头 + 位置中枢偏低(10~50) + 贴轨道线下方 -3~0% 浅回踩。全市场回测3日胜率65%/+2.0%、10日53%/+1.7%，正期望，是唯一有正 edge 的回踩签名",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone",
            position_index_min=10, position_index_max=50,
            orbit_dist_min=-3, orbit_dist_max=0,
        ),
    ),
    "deep": Strategy(
        key="deep",
        name="深回踩（周线空头超卖接飞刀）",
        description="周线空头 + 日线空头 + 跌破轨道线 + 深度超卖(pos<10) + 主力雷达极弱(wave<0.45)。⚠️ 全市场回测10日胜率42%/-0.4%，负期望，属接飞刀，仅博超跌脉冲反弹、风险高",
        filters=ScreenerFilter(
            weekly_gs_signal="S_zone", gs_signal="S_zone",
            orbit_status=["below2"], position_index_max=10, radar_wave_max=0.45,
        ),
    ),
    "c": Strategy(
        key="c",
        name="极早期底部启动（决策线下方）",
        description="站上轨道线但仍在决策线(EMA39)下方 + 14周期低位，极早期启动点（回测：持有1/3/5/10日胜率75.1%/95.8%/86.1%/64.0%，样本少192个需警惕过拟合）",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone", gs_signal="G", trend_status="to_red",
            position_zones=["low", "neutral"], orbit_status=["above2"],
            decision_status="below",
        ),
    ),
    "d": Strategy(
        key="d",
        name="站上轨道线当天突破",
        description="周线多头 + 日线金叉 + 当天上穿轨道线且处低位，突破追涨（回测：持有1/3/5/10日胜率60.0%/60.5%/53.8%/47.2%）",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone", orbit_status=["cross_up"], gs_signal="G",
            decision_status="above", trend_status="to_red",
            position_zones=["low", "neutral"],
        ),
    ),
    "e": Strategy(
        key="e",
        name="箱体震荡股池",
        description="识别「可以放心做波段、不用担心突然变长期单边下跌」的箱体震荡/震荡向上票（附件 v3 口径 14 条形态条件：中轴斜率-8~+25%、R²≤0.5、箱体宽度1.5~3.5倍、年化波动率45~85%、回撤-65~-30%、MA250上方15~75%、底部抬高≥1.04、箱顶箱底各触及≥3次、日均额≥0.8亿、近120日斜率≥-12%、近120日回撤≥-36%、单边下跌窗口占比≤38%、低点重心比≥0.93），再叠加 v4 网格纪律（近250日箱内位置0.08~0.55、到箱顶空间≥20%、中轴穿越≥8次、单边均长≤20天、箱顶触及≥5天）。核心是低点重心比识别「底部还在往下走」的单边下跌基因，箱顶触及验证「到箱顶空间不是孤峰幻觉」。⚠️ 纯形态观察池：静态形态快照非择时信号，仅供人工盯盘/波段参考",
        filters=ScreenerFilter(
            # v3 14 条形态条件（一条不放宽）
            box_slope_min=-8, box_slope_max=25,
            box_r2_max=0.50,
            box_ratio_min=1.5, box_ratio_max=3.5,
            box_vol_min=45, box_vol_max=85,
            box_mdd_min=-65, box_mdd_max=-30,
            box_above250_min=15, box_above250_max=75,
            box_lift_min=1.04,
            box_touch_min=3,
            box_amt60_min=0.8,
            box_s120_min=-12,
            box_dd4_min=-36,
            box_negr_max=38,
            box_low_center_min=0.93,
            # v4 网格纪律（宽口径；严口径可前端收紧 room≥30/cross≥10/avg_run≤15/amt60≥1.0）
            box_pos250_min=0.08, box_pos250_max=0.55,
            box_room_min=20.0,
            box_cross_min=8,
            box_avg_run_max=20.0,
            box_top250_min=5,
        ),
    ),
}


def get_strategy(key: str) -> Strategy | None:
    return STRATEGIES.get(key)


def list_strategies() -> list[dict]:
    """返回 6 个策略（含完整 filters dict，供前端应用）。"""
    return [
        {
            "key": s.key,
            "name": s.name,
            "description": s.description,
            "filters": s.filters.model_dump(exclude_none=True),
        }
        for s in STRATEGIES.values()
    ]
