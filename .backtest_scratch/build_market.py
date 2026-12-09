"""重算全市场逐日信号，额外保留 position_index / orbit_dist 连续值。

用途：全市场验证深回踩/浅回踩签名（签名依赖连续 position_index 与 orbit_dist，
而 /tmp/backtest_history.parquet 只存了离散 position_zone / orbit_status，不够用）。

直接读 K 线缓存文件（绕过 get_kline 的 stale 判断，避免触发联网抓取），
并行重算 4205 只股票的逐日全维度信号，输出到 /tmp/backtest_market_full.parquet。
"""
import sys
from pathlib import Path

sys.path.insert(0, "/Users/luhui/Desktop/AI_project/TradingAgents-AShare")

import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed

from tradingagents.screener.cache import CACHE_DIR
from tradingagents.indicators.niuxiong_line import (
    calculate_niuxiong_line, calculate_gs_strategy, calculate_radar_indicator,
)
from tradingagents.indicators.position_index import calculate_position_index
from tradingagents.indicators.trend_strength import calculate_trend_strength
from tradingagents.indicators.signal_history import (
    derive_daily_signals, derive_weekly_gs_status, WEEKLY_GS_ZONE_LOOKBACK,
)

OUT = "/tmp/backtest_market_full.parquet"


def aggregate_daily(df, period="weekly"):
    if df.empty:
        return df
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"] if "date" in df.columns else df.index)
    df["group"] = (df["date"].dt.isocalendar().year.astype(str) + "-W"
                   + df["date"].dt.isocalendar().week.astype(str).str.zfill(2))
    agg = df.groupby("group").agg(
        open=("open", "first"), high=("high", "max"), low=("low", "min"),
        close=("close", "last"), volume=("volume", "sum"),
        _last_date=("date", "last"),
    ).reset_index()
    agg["date"] = agg["_last_date"].dt.strftime("%Y-%m-%d")
    agg = agg.drop(columns=["group", "_last_date"]).set_index("date")
    return agg


def compute(code: str, suffix: str) -> list:
    symbol = f"{code}.{suffix}"
    path = CACHE_DIR / f"{code}_{suffix}.parquet"
    try:
        df = pd.read_parquet(path)
    except Exception:
        return []
    if df is None or df.empty or "close" not in df.columns:
        return []

    # 统一日期来源：优先 date 列，其次 DatetimeIndex
    if "date" in df.columns:
        date_s = pd.to_datetime(df["date"], errors="coerce")
    elif isinstance(df.index, pd.DatetimeIndex):
        date_s = pd.to_datetime(df.index)
    else:
        return []
    if date_s.isna().all():
        return []

    df = df.sort_values("date" if "date" in df.columns else df.index).reset_index(drop=True)
    nx = calculate_niuxiong_line(df.copy())
    pos = calculate_position_index(df.copy())
    gs = calculate_gs_strategy(df.copy())
    ts = calculate_trend_strength(df.copy())
    radar = calculate_radar_indicator(df.copy().reset_index(drop=True))
    if len(nx) < 2:
        return []

    dates = date_s.dt.strftime("%Y-%m-%d").tolist()
    close_v = nx["close"].values
    decision_v = nx["decision_line"].values
    bull_v = nx["bull_line"].values
    orbit_v = nx["orbit_line"].values
    zones_v = pos["zone"].astype(str).tolist()
    gs_buy_v = gs["gs_buy"].fillna(False).astype(bool).tolist()
    gs_sell_v = gs["gs_sell"].fillna(False).astype(bool).tolist()
    trend_v = ts["trend_strength"].fillna(0).values
    radar_v = radar["radar_wave"].values

    rows = derive_daily_signals(
        dates=dates, close=close_v, decision_line=decision_v, bull_line=bull_v,
        orbit_line=orbit_v, zones=zones_v, gs_buy=gs_buy_v, gs_sell=gs_sell_v,
        trend_strength=trend_v, radar_wave=radar_v, symbol=symbol,
    )

    # 补连续字段：rows[k] 对应原始序列 index k+1（derive_daily_signals 跳过首日）
    pos_idx = pos["position_index"].values
    for k, r in enumerate(rows):
        si = k + 1
        pv = pos_idx[si]
        r["position_index"] = round(float(pv), 2) if not pd.isna(pv) else None
        o = orbit_v[si]
        c = close_v[si]
        if (not pd.isna(o)) and (not pd.isna(c)) and o != 0:
            r["orbit_dist"] = round(float((c - o) / o * 100), 2)
        else:
            r["orbit_dist"] = None

    # 周线 GS 状态
    try:
        weekly_df = aggregate_daily(df, "weekly")
        if len(weekly_df) >= 1:
            weekly_df.index = pd.to_datetime(weekly_df.index)
            gs_w = calculate_gs_strategy(weekly_df)
            if len(gs_w) >= 1:
                week_keys = [f"{d.isocalendar().year}-W{d.isocalendar().week:02d}"
                             for d in weekly_df.index]
                w_buy = gs_w["gs_buy"].fillna(False).astype(bool).tolist()
                w_sell = gs_w["gs_sell"].fillna(False).astype(bool).tolist()
                week_map = derive_weekly_gs_status(week_keys, w_buy, w_sell,
                                                   WEEKLY_GS_ZONE_LOOKBACK)
                for r in rows:
                    d = pd.Timestamp(r["date"])
                    wk = f"{d.isocalendar().year}-W{d.isocalendar().week:02d}"
                    r["weekly_gs_status"] = week_map.get(wk)
    except Exception:
        pass

    return rows


def main() -> None:
    files = sorted(CACHE_DIR.glob("*.parquet"))
    tasks = []
    for p in files:
        stem = p.stem  # e.g. 000004_SZ
        code, suffix = stem.split("_")
        tasks.append((code, suffix))

    print(f"[build_market] 共 {len(tasks)} 只股票，开始并行重算...", flush=True)
    rows_all = []
    done = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(compute, c, s): (c, s) for c, s in tasks}
        for fut in as_completed(futures):
            done += 1
            try:
                r = fut.result()
            except Exception:
                r = []
            rows_all.extend(r or [])
            if done % 500 == 0:
                print(f"[build_market] 进度 {done}/{len(tasks)} 累计 {len(rows_all)} 行", flush=True)

    df = pd.DataFrame(rows_all)
    df.to_parquet(OUT, index=False)
    print(f"[build_market] 完成：{len(df)} 行，{df['symbol'].nunique()} 只股票 -> {OUT}", flush=True)
    print(f"[build_market] 列：{list(df.columns)}", flush=True)


if __name__ == "__main__":
    main()
