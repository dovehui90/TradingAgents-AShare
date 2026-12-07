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
