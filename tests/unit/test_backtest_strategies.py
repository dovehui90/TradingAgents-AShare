import pandas as pd
from api.schemas import ScreenerFilter
from tradingagents.screener.backtest import sort_frame, forward_returns, evaluate_strategy


def _frame():
    return pd.DataFrame([
        {"date": "2026-12-01", "symbol": "000001.SZ", "price": 10.0,
         "gs_status": "G", "position_zone": "low"},
        {"date": "2026-12-02", "symbol": "000001.SZ", "price": 11.0,
         "gs_status": "G", "position_zone": "low"},
        {"date": "2026-12-03", "symbol": "000001.SZ", "price": 9.0,
         "gs_status": "G", "position_zone": "low"},
        {"date": "2026-12-01", "symbol": "600000.SH", "price": 20.0,
         "gs_status": "S", "position_zone": "high"},
        {"date": "2026-12-02", "symbol": "600000.SH", "price": 21.0,
         "gs_status": "S", "position_zone": "high"},
        {"date": "2026-12-03", "symbol": "600000.SH", "price": 22.0,
         "gs_status": "S", "position_zone": "high"},
    ])


def test_forward_returns_n1():
    df = sort_frame(_frame())
    fwd = forward_returns(df, 1)
    # 000001: 10→11 (+10%), 11→9 (-18.18%), 末日无次日 → NaN
    assert round(fwd[0], 4) == 0.10
    assert round(fwd[1], 4) == -0.1818
    assert pd.isna(fwd[2])


def test_evaluate_strategy_win_rate():
    df = _frame()
    stats = evaluate_strategy(df, ScreenerFilter(gs_signal="G"), holdings=[1])
    h = stats["hold_1"]
    # 命中 gs_status==G：000001 前两日有次日（+10% 赢，-18.18% 输）→ 胜率 50%
    assert h["samples"] == 2
    assert h["win_rate"] == 0.5
    assert round(h["avg_return"], 4) == round((0.10 - 0.1818) / 2, 4)
