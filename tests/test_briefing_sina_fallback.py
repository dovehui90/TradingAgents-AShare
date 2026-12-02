"""Tests for briefing_service 新浪→腾讯回退源解析。

回归用例：新服务器 IP 被新浪 hq.sinajs.cn 封禁，盘前速递/短线复盘里的
汇率、中概股 ADR、美股科技板块、商品（黄金/原油）需要腾讯/东财回退。
"""
import pandas as pd
import pytest
from unittest.mock import patch

import urllib.request

from api.services import briefing_service


class _FakeResp:
    def __init__(self, raw_bytes):
        self._b = raw_bytes

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _us_stock_raw(code: str, name: str, price: str, chg_amt: str, chg_pct: str) -> str:
    """构造合法的腾讯美股行情返回（us+代码，字段索引与 qt.gtimg.cn 一致）。"""
    vals = [""] * 40
    vals[1] = name
    vals[2] = code + ".N"
    vals[3] = price
    vals[4] = "88.03"
    vals[5] = "88.39"
    vals[30] = "2026-12-01 16:04:44"
    vals[31] = chg_amt
    vals[32] = chg_pct
    vals[33] = "89.29"
    vals[34] = "87.79"
    vals[36] = "8088703"
    vals[37] = "715248157"
    return f'v_{code}="' + "~".join(vals) + '";'


def test_fetch_fx_tencent_parses_usdcny():
    """腾讯 whUSDCNY 汇率解析：latest=6.6618, prev_close=6.6632。"""
    raw = (
        'v_whUSDCNY="310~美元人民币~USDCNY~6.6618~0~20261202125841~6.6632~6.6625~'
        '6.6668~6.6605~6.6618~6.6622~-0.0014~-0.02~-0.09~-0.09~-0.19~-0.87~-4.65~'
        '7.0722~6.6449~2026-12-02";'
    )
    with patch.object(urllib.request, "urlopen", return_value=_FakeResp(raw.encode("gbk"))):
        item = briefing_service._fetch_fx_tencent()

    assert item is not None
    assert item["symbol"] == "USDCNY"
    assert item["close"] == pytest.approx(6.6618, abs=1e-4)
    # (6.6618 - 6.6632) / 6.6632 * 100 ≈ -0.021%
    assert item["change_pct"] == pytest.approx(-0.021, abs=0.01)


def test_fetch_adrs_tencent_parses_us_stocks():
    """腾讯 us+代码 中概股 ADR 解析。"""
    adr_symbols = {"BABA": "阿里巴巴", "JD": "京东"}
    raw = (
        _us_stock_raw("usBABA", "阿里巴巴", "88.55", "0.52", "0.59") + "\n"
        + _us_stock_raw("usJD", "京东", "30.20", "-0.10", "-0.33")
    )
    with patch.object(urllib.request, "urlopen", return_value=_FakeResp(raw.encode("gbk"))):
        results = briefing_service._fetch_adrs_tencent(adr_symbols)

    assert len(results) == 2
    by_sym = {r["symbol"]: r for r in results}
    assert by_sym["BABA"]["close"] == pytest.approx(88.55)
    assert by_sym["BABA"]["change_pct"] == pytest.approx(0.59)
    assert by_sym["BABA"]["change_amt"] == pytest.approx(0.52)
    assert by_sym["JD"]["name"] == "京东"


def test_fetch_us_prices_tencent_maps_gb_to_us():
    """腾讯美股价格解析，key 映射回 gb_ 代码。"""
    codes = ["gb_nvda", "gb_qqq"]
    raw = (
        _us_stock_raw("usNVDA", "英伟达", "156.67", "2.10", "1.36") + "\n"
        + _us_stock_raw("usQQQ", "纳指100ETF-Invesco", "670.01", "-1.20", "-0.18")
    )
    with patch.object(urllib.request, "urlopen", return_value=_FakeResp(raw.encode("gbk"))):
        prices = briefing_service._fetch_us_prices_tencent(codes)

    assert "gb_nvda" in prices and "gb_qqq" in prices
    assert prices["gb_nvda"]["close"] == pytest.approx(156.67)
    assert prices["gb_nvda"]["change_pct"] == pytest.approx(1.36)
    assert prices["gb_qqq"]["close"] == pytest.approx(670.01)


def test_fetch_commodities_em_extracts_gold_and_oil():
    """东财全球期货：提取黄金 GC00Y 与原油最近 CL 合约。"""
    df = pd.DataFrame({
        "代码": ["CN00Y", "GC00Y", "CL27F", "CL27G"],
        "名称": ["A50期指", "COMEX黄金", "NYMEX原油2701", "NYMEX原油2702"],
        "最新价": [12947.0, 3628.6, 86.68, 85.48],
        "涨跌幅": [-0.71, 0.02, 0.31, 0.29],
    })
    with patch.object(briefing_service, "_ak_futures_global_spot_em", return_value=df):
        items = briefing_service._fetch_commodities_em()

    assert len(items) == 2
    by_name = {i["name"]: i for i in items}
    assert "黄金" in by_name and "原油" in by_name
    assert by_name["黄金"]["close"] == pytest.approx(3628.6)
    assert by_name["原油"]["close"] == pytest.approx(86.68)
