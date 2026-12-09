import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals_v2.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1

# 深超跌反弹框架（周线空头 + 决策下 + 牛线下 + 日GS空头区 + 趋势绿持）
base = (
    jun["weekly_gs_status"].isin(["S", "S_zone"])
    & (jun["decision_status"] == "below")
    & (jun["bull_status"] == "below")
    & (jun["gs_status"] == "S_zone")
    & (jun["trend_status"] == "green_hold")
)


def stat(s):
    out = []
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        if len(r):
            out.append(f"{n}日:{(r>0).mean():.0%}/{r.mean():+.2%}")
        else:
            out.append(f"{n}日:N/A")
    return "  ".join(out) + f"  n={len(s)}"


print("=" * 100)
print("【雷达波动线 radar_wave 阈值扫描】（框架固定：周线空头+决策下+牛线下+GS空头区+趋势绿持）")
print("=" * 100)
for thr in [0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.70, 0.80, 1.0, None]:
    if thr is None:
        s = jun[base]
        lab = "不限制"
    else:
        s = jun[base & (jun["radar_wave"] < thr)]
        lab = f"wave<{thr:.2f}"
    print(f"  {lab:<14} {stat(s)}")

print()
print("=" * 100)
print("【位置百分位 position_index 阈值扫描】（框架同上）")
print("=" * 100)
for thr in [5, 8, 10, 12, 15, 18, 20, 25, 30, 40, None]:
    if thr is None:
        s = jun[base]
        lab = "不限制"
    else:
        s = jun[base & (jun["position_index"] < thr)]
        lab = f"pos<{thr}"
    print(f"  {lab:<14} {stat(s)}")

print()
print("=" * 100)
print("【雷达平均线 radar_avg 阈值扫描】（框架同上）")
print("=" * 100)
for thr in [0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7, None]:
    if thr is None:
        s = jun[base]
        lab = "不限制"
    else:
        s = jun[base & (jun["radar_avg"] < thr)]
        lab = f"avg<{thr:.2f}"
    print(f"  {lab:<14} {stat(s)}")

print()
print("=" * 100)
print("【雷达波动线 × 位置百分位 交叉扫描】（框架同上）")
print("=" * 100)
print("          " + "".join(f"pos<{p:<4}" for p in [10, 15, 20, 25]))
for wt in [0.30, 0.35, 0.40, 0.50, 0.60]:
    row = f"wave<{wt:.2f}  "
    for pt in [10, 15, 20, 25]:
        s = jun[base & (jun["radar_wave"] < wt) & (jun["position_index"] < pt)]
        if len(s):
            r3 = s["fwd3"].dropna()
            row += f"{len(s)}/{((r3>0).mean()*100):.0f}% ".ljust(11)
        else:
            row += "-".ljust(11)
    print(row)
print("  (每格 = 样本数/3日胜率)")
