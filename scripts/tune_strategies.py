"""调优脚本：缓存历史信号，一次评估多个策略变体的胜率对比（不重算 K 线）。

用法：.venv/bin/python scripts/tune_strategies.py
历史信号缓存到 /tmp/backtest_history.parquet，二次运行直接读缓存（快）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from api.schemas import ScreenerFilter  # noqa: E402
from tradingagents.screener.backtest import (  # noqa: E402
    symbols_from_cache, load_history, evaluate_strategy,
)

HIST_CACHE = Path("/tmp/backtest_history.parquet")


def get_history() -> pd.DataFrame:
    if HIST_CACHE.exists():
        df = pd.read_parquet(HIST_CACHE)
        print(f"[tune] 从缓存读历史: {len(df)} 行", flush=True)
        return df
    symbols = symbols_from_cache()
    print(f"[tune] 重算 {len(symbols)} 只股票历史信号...", flush=True)
    df = load_history(symbols, max_days=200)
    df.to_parquet(HIST_CACHE, index=False)
    print(f"[tune] 历史已缓存: {len(df)} 行", flush=True)
    return df


def main() -> None:
    df = get_history()
    variants: list[tuple[str, ScreenerFilter]] = [
        # A 系列：周线趋势 + 日线金叉（当前最优，尝试进一步收紧/加确认）
        ("A-基线(当前)", ScreenerFilter(weekly_gs_signal="G_zone", bull_status="above", decision_status="above", gs_signal="G", trend_status="to_red", position_zones=["low", "neutral"])),
        ("A-trend持红", ScreenerFilter(weekly_gs_signal="G_zone", bull_status="above", decision_status="above", gs_signal="G", trend_status="red_hold", position_zones=["low", "neutral"])),
        ("A-位置只low", ScreenerFilter(weekly_gs_signal="G_zone", bull_status="above", decision_status="above", gs_signal="G", trend_status="to_red", position_zones=["low"])),
        ("A-加轨道above2", ScreenerFilter(weekly_gs_signal="G_zone", bull_status="above", decision_status="above", gs_signal="G", trend_status="to_red", position_zones=["low", "neutral"], orbit_status=["above2"])),
        ("A-去牛熊线", ScreenerFilter(weekly_gs_signal="G_zone", decision_status="above", gs_signal="G", trend_status="to_red", position_zones=["low", "neutral"])),
        # B 系列：超卖反弹（当前无 edge，尝试加趋势确认）
        ("B-基线(当前)", ScreenerFilter(position_zones=["oversold", "oversold_to_low"], orbit_status=["cross_up"], trend_status="to_red", gs_signal="G")),
        ("B-加周线多头", ScreenerFilter(position_zones=["oversold", "oversold_to_low"], orbit_status=["cross_up"], trend_status="to_red", gs_signal="G", weekly_gs_signal="G_zone")),
        ("B-加牛熊线", ScreenerFilter(position_zones=["oversold", "oversold_to_low"], orbit_status=["cross_up"], trend_status="to_red", gs_signal="G", bull_status="above")),
        # C 系列：趋势突破（当前无 edge，尝试加周线确认）
        ("C-基线(当前)", ScreenerFilter(orbit_status=["cross_up"], gs_signal="G", bull_status="above", decision_status="above", trend_status="to_red")),
        ("C-加周线多头", ScreenerFilter(orbit_status=["cross_up"], gs_signal="G", bull_status="above", decision_status="above", trend_status="to_red", weekly_gs_signal="G_zone")),
        # D 系列：双级别多头中继（样本过大，尝试收紧日线信号）
        ("D-基线(当前)", ScreenerFilter(weekly_gs_signal="G_zone", gs_signal="G_zone", bull_status="above", decision_status="above", trend_status="red_hold", position_zones=["neutral", "high"])),
        ("D-日线改G", ScreenerFilter(weekly_gs_signal="G_zone", gs_signal="G", bull_status="above", decision_status="above", trend_status="red_hold", position_zones=["neutral"])),
    ]

    holdings = [1, 3, 5, 10]
    header = f"{'变体':24s}" + "".join(f"持有{n}日(胜率/均/样)".rjust(24) for n in holdings)
    print("\n" + header, flush=True)
    print("-" * len(header), flush=True)
    for name, f in variants:
        s = evaluate_strategy(df, f, holdings)
        row = f"{name:24s}"
        for n in holdings:
            h = s[f"hold_{n}"]
            w = f"{h['win_rate']:.1%}" if h["win_rate"] is not None else "N/A"
            row += f"{w}/{h['avg_return']:+.2%}/{h['samples']}".rjust(24)
        print(row, flush=True)


if __name__ == "__main__":
    main()
