import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals_v3.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1

jun["prev_orbit"] = jun["orbit_status"].shift(1)
jun["is_cu"] = (jun["orbit_status"] == "cross_up") & (jun["prev_orbit"] != "cross_up")
jun["before_cu1"] = jun["is_cu"].shift(-1)
jun["before_cu2"] = jun["is_cu"].shift(-2)

buy = jun[jun["before_cu1"].fillna(False) | jun["before_cu2"].fillna(False)].drop_duplicates(subset=["date"]).copy()

def stat(s):
    cells = []
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        cells.append(f"{n}日:{(r>0).mean():.0%}/{r.mean():+.2%}")
    return "  ".join(cells) + f"  n={len(s)}"

print("=== 50个买点的 orbit_dist（收盘价距离轨道线 %）分布 ===")
v = buy["orbit_dist"].dropna()
print(f"  min={v.min():.2f}%  p25={v.quantile(.25):.2f}%  p50={v.quantile(.5):.2f}%  p75={v.quantile(.75):.2f}%  max={v.max():.2f}%")
print(f"  orbit_dist<0（轨道线下方）的买点: {(buy['orbit_dist']<0).sum()}/{len(buy)}")
print(f"  orbit_dist>=0（已在线上）的买点: {(buy['orbit_dist']>=0).sum()}/{len(buy)}")

print("\n=== 50个买点 orbit_dist 分桶 ===")
bins = [-100, -8, -5, -3, -2, -1, 0, 1, 2, 5, 100]
labels = ["<-8%", "-8~-5", "-5~-3", "-3~-2", "-2~-1", "-1~0", "0~1", "1~2", "2~5", ">5%"]
buy["od_bin"] = pd.cut(buy["orbit_dist"], bins=bins, labels=labels)
for lab in labels:
    s = buy[buy["od_bin"] == lab]
    if len(s):
        print(f"  orbit_dist {lab:<8} {stat(s)}")

print("\n=== 关键：在「轨道线下方(below2)」的日子里，orbit_dist 阈值作为 point-in-time 选择器 ===")
below = jun[jun["orbit_status"] == "below2"].copy()
below["is_buy"] = below["before_cu1"].fillna(False) | below["before_cu2"].fillna(False)
print(f"  全时段 orbit=below2 的日子: {len(below)} 个，其中「前1-2日买点」= {int(below['is_buy'].sum())} 个")

print("\n  below2 日子里，用 orbit_dist 阈值筛（orbit_dist > 阈值 表示逼近轨道线）：")
for thr in [-10, -8, -5, -4, -3, -2, -1.5, -1]:
    s = below[below["orbit_dist"] > thr]
    n_buy = int(s["is_buy"].sum())
    recall = n_buy / 50 * 100
    # 这些日子后续收益
    print(f"    orbit_dist>{thr:>4}% : 命中 {len(s)} 天，含买点 {n_buy} 个(召回{recall:.0f}%)，买点收益={stat(s[s['is_buy']])}")

print("\n=== below2 日子，组合信号（orbit_dist 逼近 + 各指标）能否更精准召回买点 ===")
for cond_name, cond in [
    ("orbit_dist>-3%", below["orbit_dist"] > -3),
    ("+position<40", (below["orbit_dist"] > -3) & (below["position_index"] < 40)),
    ("+radar<1.0", (below["orbit_dist"] > -3) & (below["radar_wave"] < 1.0)),
    ("+decision below", (below["orbit_dist"] > -3) & (below["decision_status"] == "below")),
    ("+trend绿(to_green/green_hold)", (below["orbit_dist"] > -3) & (below["trend_status"].isin(["to_green", "green_hold"]))),
]:
    s = below[cond]
    n_buy = int(s["is_buy"].sum())
    recall = n_buy / 50 * 100
    precision = n_buy / len(s) * 100 if len(s) else 0
    print(f"  {cond_name:<32} 命中{len(s)}天 买点{n_buy}(召回{recall:.0f}% 精度{precision:.0f}%)")
