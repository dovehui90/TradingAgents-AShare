import pandas as pd
import numpy as np
import itertools

HOLD = [1, 3, 5, 10]

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1
jun["wdir"] = jun["weekly_gs_status"].apply(
    lambda v: "多头" if v in ("G", "G_zone") else ("空头" if v in ("S", "S_zone") else "无")
)


def stat(s):
    out = {}
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        out[n] = (r > 0).mean() if len(r) else np.nan
        out[f"avg{n}"] = r.mean() if len(r) else np.nan
    out["n"] = len(s)
    return out


def fmt(st):
    cells = [f"{n}日:{st[n]:.0%}/{st[f'avg{n}']:+.1%}" for n in HOLD if not pd.isna(st[n])]
    return "  ".join(cells) + f"  n={st['n']}"


def report(rows, label, sort_key=3, top=40):
    rows_sorted = sorted(rows, key=lambda r: (-r[1][sort_key], -r[1]["n"]))
    print(f"\n--- {label}（按{sort_key}日胜率排序，top{top}）---")
    for desc, st in rows_sorted[:top]:
        print(f"  {desc:<46} {fmt(st)}")


# ============ 周线多头：组合搜索 ============
sub = jun[jun["wdir"] == "多头"]
print("=" * 100)
print("【周线多头】组合搜索 (总样本 %d)" % len(sub))
print("=" * 100)

# 1) 位置 × 决策 × 牛线 三线组合
rows = []
for pos in ["oversold", "low", "neutral"]:
    for dec in ["below", "above"]:
        for bull in ["below", "above"]:
            s = sub[(sub["position_zone"] == pos) & (sub["decision_status"] == dec) & (sub["bull_status"] == bull)]
            if len(s) >= 4:
                rows.append((f"pos={pos} dec={dec} bull={bull}", stat(s)))
report(rows, "1. 位置×决策×牛线 三线组合")

# 2) 深超跌基底（pos∈{oversold,low} & dec=below & bull=below）+ 各维度增量
deep = (sub["position_zone"].isin(["oversold", "low"])) & (sub["decision_status"] == "below") & (sub["bull_status"] == "below")
base = sub[deep]
print(f"\n=== 深超跌基底: {fmt(stat(base))} ===")

rows = []
for trend in ["to_green", "green_hold", "red_hold", "to_red"]:
    s = base[base["trend_status"] == trend]
    if len(s) >= 4:
        rows.append((f"深超跌 + trend={trend}", stat(s)))
report(rows, "2. 深超跌 + trend_status")

rows = []
for gs in ["G", "G_zone", "S", "S_zone"]:
    s = base[base["gs_status"] == gs]
    if len(s) >= 4:
        rows.append((f"深超跌 + gs={gs}", stat(s)))
report(rows, "3. 深超跌 + gs_status")

rows = []
for thr in [0.3, 0.4, 0.5, 0.6, 0.7, 1.0]:
    s = base[base["radar_wave"] < thr]
    if len(s) >= 4:
        rows.append((f"深超跌 + radar<{thr}", stat(s)))
report(rows, "4. 深超跌 + radar 阈值")

# 3) 深超跌+雷达<0.5 基底 + trend/gs 再叠加
base2 = base & (sub["radar_wave"] < 0.5)
b2 = sub[base2]
print(f"\n=== 深超跌+雷达<0.5 基底: {fmt(stat(b2))} ===")
rows = []
for trend in ["to_green", "green_hold", "red_hold", "to_red"]:
    s = b2[b2["trend_status"] == trend]
    if len(s) >= 3:
        rows.append((f"基+trend={trend}", stat(s)))
report(rows, "5. 深超跌+雷达<0.5 再 + trend_status", top=20)

rows = []
for gs in ["G", "G_zone", "S", "S_zone"]:
    s = b2[b2["gs_status"] == gs]
    if len(s) >= 3:
        rows.append((f"基+gs={gs}", stat(s)))
report(rows, "6. 深超跌+雷达<0.5 再 + gs_status", top=20)

# 4) 全维度笛卡尔积（限制到深超跌方向 + 关键维度），找出全局最优
print("\n" + "=" * 100)
print("【周线多头】深超跌方向全笛卡尔积（position∈{oversold,low} × dec=below × bull=below 已固定，扫 trend×gs×radar）")
print("=" * 100)
rows = []
for trend in [None, "to_green", "green_hold", "red_hold"]:
    for gs in [None, "G", "G_zone", "S", "S_zone"]:
        for thr in [None, 0.4, 0.5, 0.7, 1.0]:
            m = deep
            desc = "深超跌"
            if trend:
                m &= sub["trend_status"] == trend
                desc += f"+{trend}"
            if gs:
                m &= sub["gs_status"] == gs
                desc += f"+{gs}"
            if thr:
                m &= sub["radar_wave"] < thr
                desc += f"+radar<{thr}"
            s = sub[m]
            if len(s) >= 3:
                rows.append((desc, stat(s)))
report(rows, "7. 深超跌全笛卡尔积（3日胜率 top40）", top=40)


# ============ 周线空头：组合搜索 ============
sub = jun[jun["wdir"] == "空头"]
print("\n" + "=" * 100)
print("【周线空头】组合搜索 (总样本 %d)" % len(sub))
print("=" * 100)

rows = []
for pos in ["oversold", "low", "neutral"]:
    for dec in ["below", "above"]:
        for bull in ["below", "above"]:
            s = sub[(sub["position_zone"] == pos) & (sub["decision_status"] == dec) & (sub["bull_status"] == bull)]
            if len(s) >= 5:
                rows.append((f"pos={pos} dec={dec} bull={bull}", stat(s)))
report(rows, "空头: 位置×决策×牛线", sort_key=5, top=25)

# 空头全笛卡尔积
deep_s = (sub["position_zone"].isin(["oversold", "low"])) & (sub["decision_status"] == "below") & (sub["bull_status"] == "below")
rows = []
for trend in [None, "green_hold", "red_hold", "to_green"]:
    for gs in [None, "S_zone", "G_zone", "S"]:
        for thr in [None, 0.5, 1.0]:
            m = deep_s
            desc = "深超跌"
            if trend:
                m &= sub["trend_status"] == trend
                desc += f"+{trend}"
            if gs:
                m &= sub["gs_status"] == gs
                desc += f"+{gs}"
            if thr:
                m &= sub["radar_wave"] < thr
                desc += f"+radar<{thr}"
            s = sub[m]
            if len(s) >= 5:
                rows.append((desc, stat(s)))
report(rows, "空头: 深超跌全笛卡尔积（5日胜率 top25）", sort_key=5, top=25)
