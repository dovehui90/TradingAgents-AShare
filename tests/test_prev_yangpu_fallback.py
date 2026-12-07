"""Tests for prev_yangpu 惯性因子兜底逻辑。

回归：旧机 12-04 盘后失败后残留一条 "15:15" 的盘中脏记录，新机残留 "15:00"，
load_prev_yangpu 靠 updated_at.endswith("15:00") 找「最近盘后值」，导致两台机器
读到不同 prev_yangpu（80.4 vs 26.6），盘中阳谱差约 15 个点。

修复：历史记录加显式 source 标记（market_close / intraday），兜底按 source 过滤，
不再依赖时间字符串格式。
"""
import json
from datetime import datetime

import pandas as pd
import pytest

from tradingagents.yang_yin import YangYinPipeline
from tradingagents.yang_yin.aggregation import load_prev_yangpu, save_snapshot, YangYinSnapshot


def _write_history(summary_dir, rows):
    pd.DataFrame(rows).to_parquet(summary_dir / "yang_yin_history.parquet", index=False)


def test_load_prev_yangpu_uses_source_marker(tmp_path):
    """盘中脏记录即使 updated_at="15:00"，也不能被当成盘后值。"""
    pipeline = YangYinPipeline(cache_dir=str(tmp_path))
    summary = pipeline.summary_dir

    today = datetime.now().strftime("%Y%m%d")
    (summary / "prev_yangpu.json").write_text(
        json.dumps({"yang_pct": 4.0, "trade_date": today, "source": "intraday"}),
        encoding="utf-8",
    )

    # 两条 updated_at 都是 "15:00"，但只有第一条是真正的盘后 market_close
    _write_history(summary, [
        {"trade_date": "20200101", "total_scored": 100, "yang_pct": 80.4,
         "yin_pct": 19.6, "updated_at": "2020-01-01 15:00", "source": "market_close"},
        {"trade_date": "20200102", "total_scored": 100, "yang_pct": 26.6,
         "yin_pct": 73.4, "updated_at": "2020-01-02 15:00", "source": "intraday"},
    ])

    assert load_prev_yangpu(pipeline) == pytest.approx(80.4)


def test_load_prev_yangpu_backward_compat_without_source(tmp_path):
    """旧历史没有 source 列时，退回 endswith('15:00') 旧逻辑，不崩。"""
    pipeline = YangYinPipeline(cache_dir=str(tmp_path))
    summary = pipeline.summary_dir

    today = datetime.now().strftime("%Y%m%d")
    (summary / "prev_yangpu.json").write_text(
        json.dumps({"yang_pct": 4.0, "trade_date": today, "source": "intraday"}),
        encoding="utf-8",
    )

    _write_history(summary, [
        {"trade_date": "20200101", "total_scored": 100, "yang_pct": 80.4,
         "yin_pct": 19.6, "updated_at": "2020-01-01 15:00"},
        {"trade_date": "20200102", "total_scored": 100, "yang_pct": 26.6,
         "yin_pct": 73.4, "updated_at": "2020-01-02 15:15"},
    ])

    assert load_prev_yangpu(pipeline) == pytest.approx(80.4)


def test_load_prev_yangpu_legacy_nan_source_treated_as_close(tmp_path):
    """历史有 source 列但旧记录 source 为 NaN（concat 后遗症）时，仍按 updated_at 判定。"""
    pipeline = YangYinPipeline(cache_dir=str(tmp_path))
    summary = pipeline.summary_dir

    today = datetime.now().strftime("%Y%m%d")
    (summary / "prev_yangpu.json").write_text(
        json.dumps({"yang_pct": 4.0, "trade_date": today, "source": "intraday"}),
        encoding="utf-8",
    )

    # 旧记录 source=NaN（updated_at 15:00 是真正的盘后），新记录 source=intraday
    _write_history(summary, [
        {"trade_date": "20200101", "total_scored": 100, "yang_pct": 80.4,
         "yin_pct": 19.6, "updated_at": "2020-01-01 15:00", "source": None},
        {"trade_date": "20200102", "total_scored": 100, "yang_pct": 26.6,
         "yin_pct": 73.4, "updated_at": "2020-01-02 15:00", "source": "intraday"},
    ])

    assert load_prev_yangpu(pipeline) == pytest.approx(80.4)


def test_save_snapshot_writes_source(tmp_path):
    """save_snapshot 落盘时带 source 字段，供 load_prev_yangpu 过滤。"""
    pipeline = YangYinPipeline(cache_dir=str(tmp_path))
    snap = YangYinSnapshot(
        trade_date="20200102", total_scored=100, yang_pct=26.6, yin_pct=73.4,
        data_time="2020-01-02 15:00", source="market_close",
    )
    save_snapshot(snap, pipeline)

    hist = pd.read_parquet(pipeline.summary_dir / "yang_yin_history.parquet")
    assert "source" in hist.columns
    assert hist.iloc[0]["source"] == "market_close"
