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
