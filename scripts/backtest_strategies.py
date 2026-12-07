"""CLI 入口：.venv/bin/python scripts/backtest_strategies.py [--holdings 1,3,5,10] [--max-days 200]"""
import argparse

from tradingagents.screener.backtest import (
    symbols_from_cache, load_history, evaluate_strategy,
)
from tradingagents.screener.strategies import STRATEGIES


def main(holdings: list[int], max_days: int) -> None:
    symbols = symbols_from_cache()
    print(f"[backtest] 从 {len(symbols)} 只股票 K 线缓存重算信号（max_days={max_days}）...", flush=True)
    df = load_history(symbols, max_days=max_days)
    if df.empty:
        print("[backtest] 无数据，无法回测")
        return
    print(f"[backtest] 历史样本：{len(df)} 行，{df['date'].nunique()} 个交易日，"
          f"{df['symbol'].nunique()} 只股票\n", flush=True)
    for key, st in STRATEGIES.items():
        stats = evaluate_strategy(df, st.filters, holdings)
        parts = [f"[{key}] {st.name}"]
        for n in holdings:
            h = stats[f"hold_{n}"]
            wr = f"{h['win_rate']:.1%}" if h["win_rate"] is not None else "N/A"
            avg = f"{h['avg_return']:+.2%}" if h["avg_return"] is not None else "N/A"
            parts.append(f"持有{n}日: 胜率{wr} 均收益{avg} 样本{h['samples']}")
        print("  ".join(parts), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdings", default="1,3,5,10")
    ap.add_argument("--max-days", type=int, default=200)
    args = ap.parse_args()
    main([int(x) for x in args.holdings.split(",")], args.max_days)
