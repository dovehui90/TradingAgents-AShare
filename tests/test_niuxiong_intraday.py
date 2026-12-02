"""Tests for intraday (盘中) real-time K-line appending in niuxiong_line.

回归用例：个股盘中实时 K 线依赖新浪 hq.sinajs.cn，当新浪封 IP 时
（新服务器 120.26.42.137 实测 403/timeout），必须回退到腾讯 qt.gtimg.cn，
否则当天实时 bar 缺失。
"""
import pandas as pd
import pytest
from datetime import datetime
from unittest.mock import patch

import urllib.request

from tradingagents.indicators import niuxiong_line


class _FakeResp:
    def __init__(self, raw_bytes):
        self._b = raw_bytes

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _tencent_raw(now: datetime) -> str:
    """构造合法的腾讯行情返回（字段索引与 qt.gtimg.cn 一致）。"""
    date_str = now.strftime("%Y%m%d") + "110942"
    fields = [
        "51", "平安银行", "000001", "12.10", "12.16", "12.11", "516828",
        "252166", "264484", "12.10", "458", "12.09", "10583", "12.08",
        "9780", "12.07", "10193", "12.06", "16737", "12.11", "829",
        "12.12", "2507", "12.13", "2681", "12.14", "2730", "12.15",
        "4469", "", date_str, "-0.06", "-0.49", "12.16", "12.06",
        "12.10/516828/625619321", "516828", "62562", "0.27", "5.40", "",
    ]
    return 'v_sz000001="' + "~".join(fields) + '";'


def _make_df(now: datetime) -> pd.DataFrame:
    today = pd.Timestamp(now.date())
    yesterday = today - pd.Timedelta(days=1)
    return pd.DataFrame({
        "open": [12.00], "high": [12.20], "low": [11.90], "close": [12.16],
        "volume": [100000.0], "amount": [100000000.0],
    }, index=[yesterday])


def test_try_append_today_row_falls_back_to_tencent_when_sina_fails():
    """新浪不可用时，回退腾讯并成功追加当天实时 bar。"""
    now = datetime.now()
    today = pd.Timestamp(now.date())
    df = _make_df(now)

    def fake_urlopen(req, timeout=8):
        url = getattr(req, "full_url", str(req))
        if "sinajs" in url:
            raise TimeoutError("sina blocked")
        return _FakeResp(_tencent_raw(now).encode("gbk"))

    with patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
        result = niuxiong_line._try_append_today_row("000001", df, exchange="sz")

    assert today in result.index.normalize()
    row = result.loc[today]
    assert row["open"] == pytest.approx(12.11)
    assert row["high"] == pytest.approx(12.16)
    assert row["low"] == pytest.approx(12.06)
    assert row["close"] == pytest.approx(12.10)
    assert row["volume"] == pytest.approx(516828.0)
    assert row["amount"] == pytest.approx(625620000.0)


def test_try_append_today_row_returns_df_when_all_sources_fail():
    """新浪与腾讯都失败时，静默返回原数据、不崩、不追加当天 bar。"""
    now = datetime.now()
    today = pd.Timestamp(now.date())
    df = _make_df(now)

    def fake_urlopen(req, timeout=8):
        raise TimeoutError("all sources blocked")

    with patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
        result = niuxiong_line._try_append_today_row("000001", df, exchange="sz")

    assert today not in result.index.normalize()
    assert len(result) == len(df)
