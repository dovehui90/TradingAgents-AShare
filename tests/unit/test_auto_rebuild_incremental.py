"""auto_rebuild 阳谱历史「增量补齐」测试。

验证 _rebuild_yangpu_history 在源码变更重建时：
1. 保留 feature panel 窗口之外的历史（窗口前 + 窗口后），不再缩水
2. prev 链起点取自旧历史窗口前最后一条（而非中性 50.0）
3. 首次运行（无旧历史）不崩溃
"""

from pathlib import Path

import pandas as pd

import tradingagents.yang_yin.auto_rebuild as arb


_DATES = ["20260101", "20260102", "20260103", "20260104", "20260105"]


class _FakePipeline:
    def __init__(self, d: Path):
        self.summary_dir = d

    def load_feature_panel(self):
        # feature panel 只覆盖中间 3 天（模拟 150 天窗口，历史有 5 天）
        return pd.DataFrame({
            "ts_code": ["000001.SZ"] * 3,
            "trade_date": _DATES[1:4],
        })

    def load_panel(self):
        return pd.DataFrame()

    def build_panel(self):
        return None

    def build_feature_panel(self):
        return None


def _write_old_history(d: Path, dates=_DATES):
    old = pd.DataFrame({
        "trade_date": dates,
        "total_scored": [10, 20, 30, 40, 50],
        "yang_pct": [10.0, 20.0, 30.0, 40.0, 50.0],
        "yin_pct": [90.0, 80.0, 70.0, 60.0, 50.0],
        "updated_at": [f"{x[:4]}-{x[4:6]}-{x[6:]} 15:00" for x in dates],
    })
    old.to_parquet(d / "yang_yin_history.parquet", index=False)
    return old


def _patch_compute(monkeypatch):
    """mock compute_factors / predict_yangpu / save_prev_yangpu，记录 prev 链。"""
    prevs = []

    def fake_compute(feat, dt, prev_yangpu=50.0):
        prevs.append(float(prev_yangpu))
        return {"prev_yangpu": prev_yangpu, "dummy": 1}

    monkeypatch.setattr("tradingagents.yang_yin.factors_v7.compute_factors", fake_compute)
    monkeypatch.setattr("tradingagents.yang_yin.model_v7.predict_yangpu", lambda f: 60.0)
    monkeypatch.setattr("tradingagents.yang_yin.aggregation.save_prev_yangpu", lambda *a, **k: None)
    return prevs


def test_rebuild_preserves_out_of_window_history(monkeypatch, tmp_path):
    """窗口前(D1)与窗口后(D5)的历史必须保留，最终仍是 5 天。"""
    _patch_compute(monkeypatch)
    _write_old_history(tmp_path)
    pipe = _FakePipeline(tmp_path)

    arb._rebuild_yangpu_history(pipe)

    result = pd.read_parquet(tmp_path / "yang_yin_history.parquet")
    assert list(result["trade_date"]) == _DATES, f"应保留全部 5 天，实际 {list(result['trade_date'])}"

    # 窗口外(D1/D5)保留原值，窗口内(D2~D4)被重算为 60.0
    assert result.iloc[0]["yang_pct"] == 10.0  # D1 保留
    assert result.iloc[4]["yang_pct"] == 50.0  # D5 保留
    assert list(result.iloc[1:4]["yang_pct"]) == [60.0, 60.0, 60.0]  # D2~D4 重算


def test_rebuild_prev_chain_starts_from_old_history(monkeypatch, tmp_path):
    """第一个重算日期(D2)的 prev 应取旧历史 D1 的 10.0，而非中性 50.0。"""
    prevs = _patch_compute(monkeypatch)
    _write_old_history(tmp_path)
    pipe = _FakePipeline(tmp_path)

    arb._rebuild_yangpu_history(pipe)

    assert prevs[0] == 10.0, f"prev 起点应取旧历史 D1 的 10.0，实际 {prevs[0]}"


def test_rebuild_first_run_no_old_history(monkeypatch, tmp_path):
    """首次运行（无旧历史）不崩溃，结果 = 重算窗口。"""
    _patch_compute(monkeypatch)
    pipe = _FakePipeline(tmp_path)

    arb._rebuild_yangpu_history(pipe)

    result = pd.read_parquet(tmp_path / "yang_yin_history.parquet")
    assert list(result["trade_date"]) == _DATES[1:4], "首次应只有窗口内 3 天"
