import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals_v2.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1

jun["prev_orbit"] = jun["orbit_status"].shift(1)
jun["is_cu"] = (jun["orbit_status"] == "cross_up") & (jun["prev_orbit"] != "cross_up")
jun["before_cu1"] = jun["is_cu"].shift(-1)
jun["before_cu2"] = jun["is_cu"].shift(-2)

buy = jun[jun["before_cu1"].fillna(False) | jun["before_cu2"].fillna(False)].drop_duplicates(subset=["date"]).copy()
buy["wdir"] = buy["weekly_gs_status"].apply(
    lambda v: "周线多头" if v in ("G", "G_zone") else "周线空头"
)


def stat(s):
    cells = []
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        cells.append(f"{n}日:{(r>0).mean():.0%}/{r.mean():+.2%}")
    return "  ".join(cells) + f"  n={len(s)}"


print("=" * 100)
print("【50个买点：单维度边际（哪个指标取值覆盖最多 + 胜率最高）】")
print("=" * 100)
for col, vals in [
    ("position_zone", ["oversold", "low", "neutral", "high"]),
    ("decision_status", ["below", "above"]),
    ("bull_status", ["below", "above"]),
    ("gs_status", ["S_zone", "S", "G_zone", "G"]),
    ("trend_status", ["green_hold", "to_green", "red_hold", "to_red"]),
    ("weekly_gs_status", ["S_zone", "G_zone"]),
]:
    print(f"\n[{col}]")
    for v in vals:
        s = buy[buy[col] == v]
        if len(s):
            print(f"  {v:<12} {stat(s)}")

print("\n" + "=" * 100)
print("【50个买点：position_index 连续阈值扫描】")
print("=" * 100)
for thr in [10, 15, 20, 25, 30, 40, 50, 60, None]:
    s = buy if thr is None else buy[buy["position_index"] < thr]
    print(f"  {'全部' if thr is None else f'pos<{thr}':<12} {stat(s)}")

print("\n" + "=" * 100)
print("【50个买点：radar_wave 连续阈值扫描】")
print("=" * 100)
for thr in [0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, None]:
    s = buy if thr is None else buy[buy["radar_wave"] < thr]
    print(f"  {'全部' if thr is None else f'wave<{thr}':<12} {stat(s)}")

print("\n" + "=" * 100)
print("【50个买点：周线多头 vs 空头，各自的细分形态】")
print("=" * 100)
for wd in ["周线多头", "周线空头"]:
    sub = buy[buy["wdir"] == wd]
    print(f"\n### {wd}（{len(sub)}个） ###")
    print(f"  position_index 中位数={sub['position_index'].median():.1f}  radar_wave中位数={sub['radar_wave'].median():.2f}")
    for col, vals in [
        ("position_zone", ["oversold", "low", "neutral", "high"]),
        ("trend_status", ["green_hold", "to_green", "red_hold"]),
        ("gs_status", ["S_zone", "S", "G_zone", "G"]),
    ]:
        for v in vals:
            s = sub[sub[col] == v]
            if len(s):
                print(f"    {col}={v:<12} {stat(s)}")
