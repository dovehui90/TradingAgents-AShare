"""Tests for 大盘点金阳谱 盘中全市场实时报价 回退源。

回归用例：新服务器 IP 被新浪封禁，tushare realtime_quote(src="sina") 全部失败，
导致 run_scan_intraday 拿不到实时报价。修复为腾讯 qt.gtimg.cn 批量拉取。
"""
import pandas as pd
import pytest

from tradingagents.yang_yin.pipeline import _parse_tencent_realtime, _ts_code_to_tencent


def _a_stock_raw(tencent_code: str, price: str, pre_close: str) -> str:
    """构造合法的腾讯 A 股实时行情返回（字段索引与 qt.gtimg.cn 一致）。"""
    code = tencent_code[2:]
    name = "平安银行" if code == "000001" else "贵州茅台"
    vals = [""] * 40
    vals[0] = "51"
    vals[1] = name
    vals[2] = code
    vals[3] = price
    vals[4] = pre_close
    vals[5] = "12.11"
    vals[6] = "516828"
    vals[30] = "20261202125900"
    vals[31] = "-0.06"
    vals[32] = "-0.49"
    vals[33] = "12.16"
    vals[34] = "12.06"
    vals[35] = f"{price}/516828/625619321"
    vals[36] = "516828"   # 成交量（手）
    vals[37] = "62562"    # 成交额（万元）
    vals[38] = "0.27"
    return f'v_{tencent_code}="' + "~".join(vals) + '";'


def test_ts_code_to_tencent():
    assert _ts_code_to_tencent("000001.SZ") == "sz000001"
    assert _ts_code_to_tencent("600519.SH") == "sh600519"
    assert _ts_code_to_tencent("830799.BJ") == "bj830799"


def test_parse_tencent_realtime_maps_and_converts_units():
    """解析腾讯批量响应：ts_code 映射 + vol(手→股) + amount(万元→元)。"""
    raw = (
        _a_stock_raw("sz000001", "12.10", "12.16") + "\n"
        + _a_stock_raw("sh600519", "1481.78", "1481.06")
    )
    df = _parse_tencent_realtime(raw)

    assert set(df.columns) == {
        "ts_code", "price", "vol", "amount", "open", "high", "low", "pre_close", "pct_chg"
    }
    assert len(df) == 2
    row = df[df["ts_code"] == "000001.SZ"].iloc[0]
    assert row["price"] == pytest.approx(12.10)
    assert row["pre_close"] == pytest.approx(12.16)
    assert row["open"] == pytest.approx(12.11)
    assert row["high"] == pytest.approx(12.16)
    assert row["low"] == pytest.approx(12.06)
    # 成交量 516828 手 → 51682800 股
    assert row["vol"] == pytest.approx(51682800.0)
    # 成交额 62562 万元 → 625620000 元
    assert row["amount"] == pytest.approx(625620000.0)
    # (12.10 - 12.16) / 12.16 * 100 ≈ -0.49
    assert row["pct_chg"] == pytest.approx(-0.49, abs=0.01)

    sh = df[df["ts_code"] == "600519.SH"].iloc[0]
    assert sh["price"] == pytest.approx(1481.78)
    assert sh["pre_close"] == pytest.approx(1481.06)


def test_parse_tencent_realtime_skips_invalid():
    """非法行/无价格行被跳过，返回空 DataFrame 不崩。"""
    df = _parse_tencent_realtime("v_sz000001=\"51~平安银行~000001~0~12.16~12.11~...\";")
    assert df.empty
