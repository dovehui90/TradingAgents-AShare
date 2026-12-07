# tradingagents/screener/strategies.py
"""选股神器「一键策略」注册表。

4 个策略的指标参数由 scripts/backtest_strategies.py 离线回测调优后写死。
这里的 filters 只用信号维度字段（日期/市值由用户在前端单独选），
字段取值必须落在 match_screener_filters 支持范围内（见单测校验）。

回测结论（4203 只股票 / 215 个交易日，持有 1/3/5/10 日胜率）：
- 最佳持有期 1-3 日，随持有期拉长胜率单调衰减，10 日基本失去优势（短线择时信号）。
- 周线多头（weekly_gs_signal=G_zone）是唯一核心 edge。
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
        name="周线趋势 + 日线金叉共振",
        description="周线多头 + 决策线上方 + 日线金叉，顺势低吸（回测：持有1/3/5/10日胜率59.3%/60.4%/53.3%/46.7%，短线1-3日最佳）",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone", decision_status="above",
            gs_signal="G", trend_status="to_red",
            position_zones=["low", "neutral"],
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
        name="趋势突破（周线多头内）",
        description="周线多头内突破轨道线 + 刚金叉，追强势启动（回测：持有1/3/5/10日胜率58.1%/58.0%/51.5%/46.4%，短线1-3日最佳）",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone",
            orbit_status=["cross_up"], gs_signal="G",
            bull_status="above", decision_status="above", trend_status="to_red",
        ),
    ),
    "d": Strategy(
        key="d",
        name="双级别多头中继",
        description="周线多头 + 日线金叉 + 趋势持红，稳健持有（回测：持有1/3/5/10日胜率50.0%/51.3%/45.6%/37.9%，中继无强edge）",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone", gs_signal="G",
            bull_status="above", decision_status="above", trend_status="red_hold",
            position_zones=["neutral"],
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
