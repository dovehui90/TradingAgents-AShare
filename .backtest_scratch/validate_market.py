import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]

df = pd.read_parquet("/tmp/backtest_history.parquet")
df = df.sort_values(["symbol", "date"]).reset_index(drop=True)

# 未来收益（point-in-time 前视，仅用于评估）
for n in HOLD:
    df[f"fwd{n}"] = df.groupby("symbol")["price"].shift(-n) / df["price"] - 1

# 周线方向
df["wdir"] = df["weekly_gs_status"].apply(
    lambda v: "周线多头" if v in ("G", "G_zone") else ("周线空头" if v in ("S", "S_zone") else "无")
)
# 牛线方向
df["bull_dir"] = df["bull_status"].map({"above": "牛线上方", "below": "牛线下方"})

# cross_up 事件（仅用于分析验证，最终策略不用）
df["prev_orbit"] = df.groupby("symbol")["orbit_status"].shift(1)
df["is_cu"] = (df["orbit_status"] == "cross_up") & (df["prev_orbit"] != "cross_up")
for k in [1, 2]:
    df[f"before_cu{k}"] = df.groupby("symbol")["is_cu"].shift(-k)

# 深超跌 point-in-time 签名（无未来数据）
deep = (df["position_zone"].isin(["oversold", "low"]))
deep = deep & (df["decision_status"] == "below") & (df["bull_status"] == "below")
df["deep"] = deep
df["deep_r50"] = deep & (df["radar_wave"] < 0.5)


def stat(s, label):
    cells = []
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        if len(r):
            cells.append(f"{n}日:{(r>0).mean():.1%}/{r.mean():+.2%}")
        else:
            cells.append(f"{n}日:N/A")
    print(f"  {label:<28} {'  '.join(cells)}  (样本={len(s)})")


print("=" * 100)
print("【TEST A】point-in-time 签名（无未来数据，候选最终策略）")
print("=" * 100)

print("\n--- A1: 深超跌签名，按周线方向 × 牛线方向 ---")
for wd in ["周线多头", "周线空头"]:
    for bd in ["牛线上方", "牛线下方"]:
        s = df[(df["wdir"] == wd) & (df["bull_dir"] == bd) & df["deep"]]
        if len(s) >= 20:
            stat(s, f"{wd} + {bd}")

print("\n--- A2: 深超跌 + 雷达<0.5，按周线方向 × 牛线方向 ---")
for wd in ["周线多头", "周线空头"]:
    for bd in ["牛线上方", "牛线下方"]:
        s = df[(df["wdir"] == wd) & (df["bull_dir"] == bd) & df["deep_r50"]]
        if len(s) >= 10:
            stat(s, f"{wd} + {bd}")

print("\n--- A3: 深超跌签名 整体（不分牛线，只分周线）---")
for wd in ["周线多头", "周线空头"]:
    s = df[(df["wdir"] == wd) & df["deep"]]
    stat(s, f"{wd} + 深超跌")
    s2 = df[(df["wdir"] == wd) & df["deep_r50"]]
    stat(s2, f"{wd} + 深超跌+雷达<0.5")

print("\n" + "=" * 100)
print("【TEST B】验证「前1-2日」故事（用 cross_up 作标签，仅分析用，非最终策略）")
print("=" * 100)

print("\n--- B1: 买在 T-2/T-1/T 的收益，按周线方向 ---")
for wd in ["周线多头", "周线空头"]:
    sub = df[df["wdir"] == wd]
    print(f"  [{wd}]")
    for label, col in [("T(当天站上)", "is_cu"), ("T-1(前1日)", "before_cu1"), ("T-2(前2日)", "before_cu2")]:
        s = sub[sub[col].fillna(False)]
        stat(s, label)

print("\n--- B2: 前1-2日买点里，深超跌签名能否进一步提纯（周线多头）---")
sub = df[df["wdir"] == "周线多头"]
buy12 = sub[(sub["before_cu1"].fillna(False)) | (sub["before_cu2"].fillna(False))]
stat(buy12, "前1-2日 全部")
stat(buy12[buy12["deep"]], "前1-2日 + 深超跌")
stat(buy12[buy12["deep_r50"]], "前1-2日 + 深超跌+雷达<0.5")

print("\n--- B3: 前1-2日买点里，深超跌签名能否进一步提纯（周线空头）---")
sub = df[df["wdir"] == "周线空头"]
buy12 = sub[(sub["before_cu1"].fillna(False)) | (sub["before_cu2"].fillna(False))]
stat(buy12, "前1-2日 全部")
stat(buy12[buy12["deep"]], "前1-2日 + 深超跌")
stat(buy12[buy12["deep_r50"]], "前1-2日 + 深超跌+雷达<0.5")
