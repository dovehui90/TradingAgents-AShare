"""Tests for ETF K-line volume support + get_kline 兜底（500 → 404 修复）。

背景：
- 场内 ETF（510300 等）之前走个股数据源，只返回 OHLC + amount，
  成交量/换手率全 None（fetch_realtime_data 没有 ETF 分支）。
- get_kline 日线分支 candles 未初始化，fetch_realtime_data 抛异常时
  触发 UnboundLocalError → 500，而不是优雅回退到 route_to_vendor。
"""
import pandas as pd
import pytest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from tradingagents.indicators import niuxiong_line


def _etf_sina_df() -> pd.DataFrame:
    """fund_etf_hist_sina 返回：成交量单位为「份」，含成交额。"""
    return pd.DataFrame({
        "date": ["2026-12-15", "2026-12-16", "2026-12-17"],
        "open": [4.05, 4.07, 4.08],
        "high": [4.09, 4.09, 4.10],
        "low": [4.03, 4.06, 4.06],
        "close": [4.07, 4.07, 4.08],
        "volume": [3616433825.0, 1642602258.0, 964429800.0],
        "amount": [14715367199.0, 6690979082.0, 3919954293.0],
        "postVol": [0.0, 0.0, 0.0],
        "postAmt": [0.0, 0.0, 0.0],
    })


def _raise(*args, **kwargs):
    raise RuntimeError("source unavailable")


def test_fetch_realtime_data_etf_uses_sina_and_has_volume():
    """场内 ETF 走 fund_etf_hist_sina，成交量「份→手」且成交额保留。"""
    niuxiong_line._kline_cache.clear()
    with patch("akshare.fund_etf_hist_sina", return_value=_etf_sina_df()), \
         patch("akshare.fund_etf_hist_em", side_effect=_raise), \
         patch("akshare.stock_zh_a_hist", side_effect=_raise), \
         patch("akshare.stock_zh_a_daily", side_effect=_raise), \
         patch("akshare.stock_zh_a_hist_tx", side_effect=_raise), \
         patch("tushare.set_token", return_value=None), \
         patch("tushare.pro_api", return_value=None), \
         patch("tushare.pro_bar", side_effect=_raise), \
         patch.object(niuxiong_line, "_try_append_today_row", side_effect=lambda s, d, **kw: d):
        result = niuxiong_line.fetch_realtime_data("510300.SH", days=250, period="daily")

    assert {"volume", "amount"}.issubset(result.columns)
    # 成交量从「份」转「手」：除以 100
    assert result["volume"].iloc[-1] == pytest.approx(964429800.0 / 100)
    assert result["amount"].iloc[-1] == pytest.approx(3919954293.0)


def test_fetch_realtime_data_stock_does_not_use_etf_sources():
    """个股不触发 ETF 源，仍走 stock_zh_a_hist。"""
    niuxiong_line._kline_cache.clear()
    stock_df = pd.DataFrame({
        "日期": ["2026-12-17"],
        "开盘": [12.0], "收盘": [12.2], "最高": [12.3], "最低": [11.9],
        "成交量": [10000], "成交额": [120000], "换手率": [0.5],
    })
    with patch("akshare.stock_zh_a_hist", return_value=stock_df), \
         patch("akshare.fund_etf_hist_sina", side_effect=AssertionError("ETF 源不应被调用")), \
         patch("akshare.fund_etf_hist_em", side_effect=AssertionError("ETF 源不应被调用")), \
         patch("tushare.set_token", return_value=None), \
         patch("tushare.pro_api", return_value=None), \
         patch("tushare.pro_bar", side_effect=_raise), \
         patch.object(niuxiong_line, "_try_append_today_row", side_effect=lambda s, d, **kw: d):
        result = niuxiong_line.fetch_realtime_data("600519.SH", days=250, period="daily")

    assert "volume" in result.columns
    assert result["volume"].iloc[-1] == pytest.approx(10000.0)


def test_get_kline_falls_back_not_crash_when_fetch_fails():
    """fetch_realtime_data 失败时走 route_to_vendor 兜底，返回 404 而非 500。"""
    from api import main as api_main

    class _Req:
        headers = {"Referer": "/analysis"}

    with patch("tradingagents.indicators.fetch_realtime_data",
               side_effect=ValueError("all sources failed")), \
         patch.object(api_main, "route_to_vendor", return_value=""), \
         patch.object(api_main, "set_config", return_value=None), \
         patch.object(api_main, "_build_runtime_config", return_value={}):
        with pytest.raises(HTTPException) as exc:
            api_main.get_kline(
                symbol="000051.SZ",
                request=_Req(),
                start_date="2023-12-19",
                end_date="2026-12-18",
                period="daily",
                db=MagicMock(),
            )

    assert exc.value.status_code == 404
