# tradingagents/screener/backtest.py
"""选股神器「一键策略」离线回测。

从本地 K 线缓存重算每只股票的逐日全维度信号，算未来 N 日收益，评估各策略胜率。
只读不写，不碰生产缓存。
"""
import pandas as pd

from api.schemas import ScreenerFilter
from tradingagents.screener.cache import CACHE_DIR
from tradingagents.screener.matching import match_screener_filters


def symbols_from_cache() -> list[str]:
    """从 K 线缓存文件名提取股票代码（000004_SZ.parquet → 000004.SZ）。"""
    out = []
    for p in CACHE_DIR.glob("*.parquet"):
        code, suffix = p.stem.split("_")
        out.append(f"{code}.{suffix}")
    return sorted(out)


def load_history(symbols: list[str], max_days: int = 200, max_workers: int = 8) -> pd.DataFrame:
    """从 K 线缓存重算每只股票近 max_days 个交易日的逐日全维度信号。"""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from api.main import _compute_signal_history

    rows: list = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(_compute_signal_history, s, False, max_days) for s in symbols]
        for fut in as_completed(futures):
            try:
                r = fut.result(timeout=600)
            except Exception:
                r = []
            rows.extend(r or [])
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["date"] = df["date"].astype(str)
    return df


def sort_frame(df: pd.DataFrame) -> pd.DataFrame:
    """按 (symbol, date) 排序并重置为 RangeIndex，供 forward_returns/evaluate 共用。"""
    return df.sort_values(["symbol", "date"]).reset_index(drop=True)


def forward_returns(df: pd.DataFrame, n: int) -> pd.Series:
    """未来第 n 个交易日收盘涨幅，对齐到 df 的行索引（df 需已 sort_frame）。"""
    return df.groupby("symbol")["price"].shift(-n) / df["price"] - 1.0


def evaluate_strategy(df: pd.DataFrame, f: ScreenerFilter, holdings: list[int]) -> dict:
    """在历史每一天统计命中策略 f 的股票，各持有期胜率/均收益/样本数。"""
    d = sort_frame(df)
    mask = d.apply(lambda row: match_screener_filters(row.to_dict(), f), axis=1)
    result: dict = {}
    for n in holdings:
        fwd = forward_returns(d, n)
        rets = fwd[mask].dropna()
        total = int(len(rets))
        wins = int((rets > 0).sum())
        result[f"hold_{n}"] = {
            "samples": total,
            "win_rate": (wins / total) if total else None,
            "avg_return": float(rets.mean()) if total else None,
        }
    return result
