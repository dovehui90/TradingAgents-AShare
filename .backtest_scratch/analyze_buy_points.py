import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals_v2.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1

# cross_up 事件：orbit_status 由非 cross_up → cross_up（连续 cross_up 只算第一天）
jun["prev_orbit"] = jun["orbit_status"].shift(1)
jun["is_cu"] = (jun["orbit_status"] == "cross_up") & (jun["prev_orbit"] != "cross_up")
# T-1 / T-2 标记
jun["before_cu1"] = jun["is_cu"].shift(-1)
jun["before_cu2"] = jun["is_cu"].shift(-2)

n_events = int(jun["is_cu"].sum())
print(f"君正 434 信号日中，「刚站上轨道线(cross_up)」事件数 = {n_events}")

# 买点集合：T-1 ∪ T-2（站上轨道线前 1-2 日）
buy = jun[jun["before_cu1"].fillna(False) | jun["before_cu2"].fillna(False)].copy()
# 一个日期可能同时是某事件的 T-1 又是另一事件的 T-2，去重
buy = buy.drop_duplicates(subset=["date"])
print(f"「站上轨道线前 1-2 日」买点（去重后）= {len(buy)} 个")
print(f"  其中 T-1(前1日) = {int(jun['before_cu1'].fillna(False).sum())} 个")
print(f"  其中 T-2(前2日) = {int(jun['before_cu2'].fillna(False).sum())} 个")

def stat(s):
    cells = []
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        cells.append(f"{n}日:{(r>0).mean():.0%}/{r.mean():+.2%}")
    return "  ".join(cells) + f"  n={len(s)}"

print("\n=== 全部买点整体收益 ===")
print(f"  {stat(buy)}")

print("\n=== 买点按周线方向分组 ===")
buy["wdir"] = buy["weekly_gs_status"].apply(
    lambda v: "周线多头" if v in ("G", "G_zone") else ("周线空头" if v in ("S", "S_zone") else "无")
)
for wd in ["周线多头", "周线空头"]:
    s = buy[buy["wdir"] == wd]
    print(f"  {wd}: {stat(s)}")

print("\n=== 买点的连续指标分布（全部买点）===")
for col in ["position_index", "radar_wave", "radar_avg", "radar_retail"]:
    v = buy[col].dropna()
    print(f"  {col:<15} min={v.min():.2f} p25={v.quantile(.25):.2f} p50={v.quantile(.5):.2f} p75={v.quantile(.75):.2f} max={v.max():.2f}")

print("\n=== 买点的分类指标分布（全部买点）===")
for col in ["position_zone", "decision_status", "bull_status", "gs_status", "trend_status", "weekly_gs_status"]:
    vc = buy[col].value_counts()
    print(f"  {col:<18} " + "  ".join(f"{k}:{v}" for k, v in vc.items()))

print("\n=== 买点里，你给的5个例子占多少 ===")
targets = ['2026-08-03','2026-09-14','2026-09-15','2026-11-26','2026-11-27']
in_buy = [t for t in targets if t in set(buy["date"])]
print(f"  5个例子中落在「前1-2日买点」内的: {in_buy}")
print(f"  即你给的例子只覆盖了 {len(in_buy)}/{len(buy)} 个买点")
