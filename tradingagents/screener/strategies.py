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
        description="识别2年横盘箱体震荡的票（480日振幅40~200%且Kaufman效率比≤0.05），标注当前箱内位置（0=箱底/100=箱顶）。⚠️ 纯形态观察池：全市场回测证明「箱内位置」无择时正期望（箱底45.7% vs 箱中39.4%，均<50%），仅供人工盯盘/波段参考，不做买卖信号",
        filters=ScreenerFilter(
            box_amplitude_min=40, box_amplitude_max=200, box_efficiency_max=0.05,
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
