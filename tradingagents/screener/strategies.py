# tradingagents/screener/strategies.py
"""选股神器「一键策略」注册表。

4 个策略的指标参数由 scripts/backtest_strategies.py 离线回测调优后写死。
这里的 filters 只用信号维度字段（日期/市值由用户在前端单独选），
字段取值必须落在 match_screener_filters 支持范围内（见单测校验）。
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
        description="周线多头 + 日线刚金叉，顺势低吸，中长线波段",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone", bull_status="above", decision_status="above",
            gs_signal="G", trend_status="to_red",
            position_zones=["low", "neutral"],
        ),
    ),
    "b": Strategy(
        key="b",
        name="超卖反弹 / 底背离反转",
        description="超卖后第一根反包，博恐慌见底反弹，短线快进快出",
        filters=ScreenerFilter(
            position_zones=["oversold", "oversold_to_low"],
            orbit_status=["cross_up"], trend_status="to_red", gs_signal="G",
        ),
    ),
    "c": Strategy(
        key="c",
        name="趋势突破 + 动量确认",
        description="突破轨道线 + 刚金叉 + 刚翻红，追强势启动点",
        filters=ScreenerFilter(
            orbit_status=["cross_up"], gs_signal="G",
            bull_status="above", decision_status="above", trend_status="to_red",
        ),
    ),
    "d": Strategy(
        key="d",
        name="双级别多头中继",
        description="周线+日线都在多头区间、趋势持红，稳健持有/回调加仓",
        filters=ScreenerFilter(
            weekly_gs_signal="G_zone", gs_signal="G_zone",
            bull_status="above", decision_status="above", trend_status="red_hold",
            position_zones=["neutral", "high"],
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
