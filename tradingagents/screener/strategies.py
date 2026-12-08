# tradingagents/screener/strategies.py
"""选股神器「一键策略」注册表。

4 个策略的指标参数由 scripts/backtest_strategies.py 离线回测调优后写死。
这里的 filters 只用信号维度字段（日期/市值由用户在前端单独选），
字段取值必须落在 match_screener_filters 支持范围内（见单测校验）。

回测结论（4203 只股票 / 215 个交易日，持有 1/3/5/10 日胜率）：
- 周线多头（weekly_gs_signal=G_zone）是唯一核心 edge（去掉直接崩）。
- 最佳持有期 1-3 日，随持有期拉长胜率单调衰减（短线择时信号）。
- 关键发现：站上轨道线（above2）后低吸强于当天突破（cross_up）；
  其中「决策线下方」decision_status=below 是极早期底部启动点，胜率最高但样本少。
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
        description="周线多头 + 日线金叉 + 站上轨道线后回踩低位低吸，不去追突破当天（回测：持有1/3/5/10日胜率62.6%/69.8%/60.7%/50.4%，短线1-3日最佳）",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone", gs_signal="G", trend_status="to_red",
            position_zones=["low", "neutral"], orbit_status=["above2"],
        ),
    ),
    "b": Strategy(
        key="b",
        name="超卖反弹（周线多头内）",
        description="周线多头内超卖后站上轨道线，博见底反弹（回测：持有1/3/5/10日胜率63.4%/66.0%/57.7%/52.2%，全周期最优）",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone",
            position_zones=["oversold", "oversold_to_low"],
            orbit_status=["cross_up"], trend_status="to_red", gs_signal="G",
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
}


def get_strategy(key: str) -> Strategy | None:
    return STRATEGIES.get(key)


def list_strategies() -> list[dict]:
    """返回 4 个策略（含完整 filters dict，供前端应用）。"""
    return [
        {
            "key": s.key,
            "name": s.name,
            "description": s.description,
            "filters": s.filters.model_dump(exclude_none=True),
        }
        for s in STRATEGIES.values()
    ]
