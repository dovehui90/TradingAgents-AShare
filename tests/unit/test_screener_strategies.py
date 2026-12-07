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
    assert set(STRATEGIES) == {"a", "b", "c", "d"}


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
    assert len(ls) == 4
    assert {"key", "name", "description", "filters"} <= set(ls[0])
    assert isinstance(ls[0]["filters"], dict)
