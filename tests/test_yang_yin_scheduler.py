"""Tests for 阳谱定时任务调度逻辑。

回归：旧机 12-04 收盘后 15:15 又误扫了一次盘中，残留 "15:15" 脏记录；
盘后 16:05 tushare 日K 未发布拿 0 行且不重试，导致盘后静默失败。
"""
import asyncio
from datetime import datetime

import pytest

from scheduler.yang_yin_scheduler import (
    _is_trading_time,
    _is_post_market_time,
    _next_intraday_action,
    _update_daily_retryable,
)


def _dt(hour, minute):
    return datetime(2026, 12, 7, hour, minute)


def test_is_trading_time_boundary():
    assert _is_trading_time(_dt(9, 30)) is True
    assert _is_trading_time(_dt(11, 30)) is True
    assert _is_trading_time(_dt(11, 31)) is False
    assert _is_trading_time(_dt(13, 0)) is True
    assert _is_trading_time(_dt(15, 0)) is True
    assert _is_trading_time(_dt(15, 1)) is False   # 收盘后


def test_is_post_market_time_moved_to_1730():
    # 旧时间 16:05 现在应判为非盘后（避免 tushare 日K 未发布就开算）
    assert _is_post_market_time(_dt(16, 5)) is False
    assert _is_post_market_time(_dt(17, 29)) is False
    assert _is_post_market_time(_dt(17, 30)) is True
    assert _is_post_market_time(_dt(18, 0)) is True


def test_next_intraday_action_mid_session_scans():
    wait, should_scan = _next_intraday_action(_dt(14, 30))
    assert should_scan is True
    assert 0 < wait <= 15 * 60 + 6


def test_next_intraday_action_at_close_does_not_schedule_past_15():
    """15:00 整分不能再排到 15:15 去扫（收盘后误扫的竞态）。"""
    wait, should_scan = _next_intraday_action(_dt(15, 0))
    assert should_scan is False
    assert wait == 60.0


def test_next_intraday_action_after_close_no_scan():
    wait, should_scan = _next_intraday_action(_dt(15, 1))
    assert should_scan is False


def test_update_daily_retryable_retries_when_no_data():
    """update_daily 返回 None（数据未发布）时重试，直到拿到数据。"""
    calls = []

    class FakePipeline:
        def update_daily(self, trade_date):
            calls.append(trade_date)
            return None if len(calls) < 3 else 100

    n = asyncio.run(_update_daily_retryable(FakePipeline(), "20261207", delay=0))
    assert n == 100
    assert len(calls) == 3


def test_update_daily_retryable_gives_up_when_data_never_arrives():
    calls = []

    class FakePipeline:
        def update_daily(self, trade_date):
            calls.append(trade_date)
            return None

    n = asyncio.run(_update_daily_retryable(FakePipeline(), "20261207", delay=0))
    assert n is None
    assert len(calls) == 3


def test_update_daily_retryable_does_not_retry_when_zero():
    """update_daily 返回 0（数据已发布但无新增，如 daily_k 缓存缺失）不重试。"""
    calls = []

    class FakePipeline:
        def update_daily(self, trade_date):
            calls.append(trade_date)
            return 0

    n = asyncio.run(_update_daily_retryable(FakePipeline(), "20261207", delay=0))
    assert n == 0
    assert len(calls) == 1
