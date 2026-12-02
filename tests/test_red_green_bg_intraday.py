"""Tests for 大盘点金阳谱 红绿背景 上证指数盘中实时快照回退。

回归用例：新服务器 IP 被新浪 hq.sinajs.cn 封禁，上证指数当日快照必须回退腾讯
qt.gtimg.cn，否则大盘红绿背景盘中缺少当天 K 线。
"""
import pandas as pd
import pytest
from datetime import datetime
from unittest.mock import patch

import urllib.request

from tradingagents.yang_yin import red_green_bg


class _FakeResp:
    def __init__(self, raw_bytes):
        self._b = raw_bytes

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _tencent_index_raw(now: datetime) -> str:
    date_str = now.strftime("%Y%m%d") + "125900"
    fields = [
        "1", "上证指数", "000001", "3662.45", "3653.22", "3655.25", "289794449",
        "0", "0", "0.00", "0", "0.00", "0", "0.00", "0", "0.00",
        "0", "0.00", "0", "0.00", "0", "0.00", "0", "0.00", "0", "0.00",
        "0", "0.00", "0", "", date_str, "9.23", "0.25", "3671.31", "3649.23",
        "3662.45/289794449/492176294033", "289794449", "49217629", "0.60", "16.73",
    ]
    return 'v_sh000001="' + "~".join(fields) + '";'


def _make_df(now: datetime) -> pd.DataFrame:
    today = pd.Timestamp(now.date())
    yesterday = today - pd.Timedelta(days=1)
    return pd.DataFrame({
        "date": [yesterday],
        "open": [3650.0],
        "high": [3660.0],
        "low": [3640.0],
        "close": [3653.22],
        "volume": [280000000.0],
    })


def test_append_index_today_snapshot_falls_back_to_tencent():
    """新浪不可用时，回退腾讯并追加当天上证指数快照。"""
    now = datetime.now()
    today = pd.Timestamp(now.date())
    df = _make_df(now)

    def fake_urlopen(req, timeout=8):
        url = getattr(req, "full_url", str(req))
        if "sinajs" in url:
            raise TimeoutError("sina blocked")
        return _FakeResp(_tencent_index_raw(now).encode("gbk"))

    with patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
        result = red_green_bg._append_index_today_snapshot(df)

    dates = pd.to_datetime(result["date"]).dt.normalize()
    assert today in dates.values
    row = result[dates == today].iloc[0]
    assert row["open"] == pytest.approx(3655.25)
    assert row["high"] == pytest.approx(3671.31)
    assert row["low"] == pytest.approx(3649.23)
    assert row["close"] == pytest.approx(3662.45)
    assert row["volume"] == pytest.approx(289794449.0)


def test_append_index_today_snapshot_returns_df_when_all_fail():
    """新浪与腾讯都失败时，原样返回、不崩、不追加当天行。"""
    now = datetime.now()
    today = pd.Timestamp(now.date())
    df = _make_df(now)

    def fake_urlopen(req, timeout=8):
        raise TimeoutError("all sources blocked")

    with patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
        result = red_green_bg._append_index_today_snapshot(df)

    dates = pd.to_datetime(result["date"]).dt.normalize()
    assert today not in dates.values
    assert len(result) == len(df)
