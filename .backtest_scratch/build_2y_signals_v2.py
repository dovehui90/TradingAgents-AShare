import sys
sys.path.insert(0, "/Users/luhui/Desktop/AI_project/TradingAgents-AShare")
import pandas as pd
from tradingagents.indicators.niuxiong_line import (
    fetch_realtime_data, calculate_niuxiong_line, calculate_gs_strategy, calculate_radar_indicator,
)
from tradingagents.indicators.position_index import calculate_position_index
from tradingagents.indicators.trend_strength import calculate_trend_strength
from tradingagents.indicators.signal_history import (
    derive_daily_signals, derive_weekly_gs_status, WEEKLY_GS_ZONE_LOOKBACK,
)

OUT = "/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals_v3.parquet"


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


def compute_signals(symbol: str, days: int = 500) -> list:
    df = fetch_realtime_data(symbol, days=days, period="daily")
    if df is None or df.empty:
        return []
    df = df.sort_index()

    nx = calculate_niuxiong_line(df.copy())
    pos = calculate_position_index(df.copy())
    gs = calculate_gs_strategy(df.copy())
    ts = calculate_trend_strength(df.copy())
    radar = calculate_radar_indicator(df.copy().reset_index(drop=True))

    if len(nx) < 2:
        return []

    if "date" in df.columns:
        date_s = pd.to_datetime(df["date"], errors="coerce")
        dates = date_s.dt.strftime("%Y-%m-%d").tolist()
    else:
        date_s = pd.to_datetime(df.index)
        dates = date_s.strftime("%Y-%m-%d").tolist()

    rows = derive_daily_signals(
        dates=dates, close=nx["close"].values, decision_line=nx["decision_line"].values,
        bull_line=nx["bull_line"].values, orbit_line=nx["orbit_line"].values,
        zones=pos["zone"].astype(str).tolist(),
        gs_buy=gs["gs_buy"].fillna(False).astype(bool).tolist(),
        gs_sell=gs["gs_sell"].fillna(False).astype(bool).tolist(),
        trend_strength=ts["trend_strength"].fillna(0).values,
        radar_wave=radar["radar_wave"].values, symbol=symbol,
    )

    # 把连续值接进去：rows[i] 对应源序列 index i+1
    pos_idx = pos["position_index"].values
    orbit_vals = nx["orbit_line"].values
    close_vals = nx["close"].values
    radar_avg = radar["radar_avg"].values
    radar_retail = radar["radar_retail"].values
    for i, r in enumerate(rows):
        si = i + 1
        r["position_index"] = round(float(pos_idx[si]), 2) if not pd.isna(pos_idx[si]) else None
        r["radar_avg"] = round(float(radar_avg[si]), 3) if not pd.isna(radar_avg[si]) else None
        r["radar_retail"] = round(float(radar_retail[si]), 3) if not pd.isna(radar_retail[si]) else None
        r["orbit_line"] = round(float(orbit_vals[si]), 2) if not pd.isna(orbit_vals[si]) else None
        if r["orbit_line"] and not pd.isna(close_vals[si]) and r["orbit_line"] != 0:
            r["orbit_dist"] = round(float((close_vals[si] - orbit_vals[si]) / orbit_vals[si] * 100), 2)
        else:
            r["orbit_dist"] = None

    weekly_df = aggregate_daily(df, "weekly")
    if len(weekly_df) >= 1:
        weekly_df.index = pd.to_datetime(weekly_df.index)
        gs_w = calculate_gs_strategy(weekly_df)
        if len(gs_w) >= 1:
            week_keys = [f"{d.isocalendar().year}-W{d.isocalendar().week:02d}"
                         for d in weekly_df.index]
            w_buy = gs_w["gs_buy"].fillna(False).astype(bool).tolist()
            w_sell = gs_w["gs_sell"].fillna(False).astype(bool).tolist()
            week_map = derive_weekly_gs_status(week_keys, w_buy, w_sell, WEEKLY_GS_ZONE_LOOKBACK)
            for r in rows:
                d = pd.Timestamp(r["date"])
                wk = f"{d.isocalendar().year}-W{d.isocalendar().week:02d}"
                r["weekly_gs_status"] = week_map.get(wk)
    return rows


frames = []
for sym, nm in [("300223.SZ", "君正股份")]:
    rows = compute_signals(sym, days=500)
    f = pd.DataFrame(rows)
    f["name"] = nm
    frames.append(f)
    print(f"{nm} {sym}: {len(rows)} 信号日", flush=True)
allf = pd.concat(frames, ignore_index=True)
allf.to_parquet(OUT, index=False)
print("saved ->", OUT, flush=True)
print("列:", list(allf.columns), flush=True)
