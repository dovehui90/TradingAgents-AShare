import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]  # 强制全周期

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1
jun["prev_orbit"] = jun["orbit_status"].shift(1)
jun["is_cu"] = (jun["orbit_status"] == "cross_up") & (jun["prev_orbit"] != "cross_up")
jun["wdir"] = jun["weekly_gs_status"].apply(lambda v: "多头" if v in ("G","G_zone") else ("空头" if v in ("S","S_zone") else "无"))


def stat(s):
    """对一个 fwd 子集返回 胜率/均值/样本 的汇总字典（按 1/3/5/10 日）"""
    out = {}
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        out[n] = (r > 0).mean() if len(r) else np.nan
        out[f"avg{n}"] = r.mean() if len(r) else np.nan
    out["n"] = len(s)
    return out


def fmt(st):
    """把 stat() 的结果格式化成一行字符串"""
    cells = []
    for n in HOLD:
        wr = f"{st[n]:.1%}" if not pd.isna(st[n]) else "N/A"
        avg = f"{st[f'avg{n}']:+.2%}" if not pd.isna(st[f'avg{n}']) else "N/A"
        cells.append(f"{n}日:{wr}/{avg}")
    return "  ".join(cells) + f"  (样本={st['n']})"


# 构建买点窗口：T-2 / T-1 / T
cu_idx = jun.index[jun["is_cu"]].tolist()
rows = []
for i in cu_idx:
    for off, lab in [(-2, "T-2(前2日)"), (-1, "T-1(前1日)"), (0, "T(站上当天)")]:
        k = i + off
        if k < 0 or k >= len(jun):
            continue
        r = jun.loc[k]
        rows.append({"lab": lab, "wdir": r["wdir"], "pos": r["position_zone"],
                     "decision": r["decision_status"], "bull": r["bull_status"],
                     "radar": r["radar_wave"], **{f"fwd{n}": r[f"fwd{n}"] for n in HOLD}})
w = pd.DataFrame(rows)

print("=== 君正：买在 T-2/T-1/T 的未来收益（1/3/5/10 日），按周线方向 ===")
for wd in ["多头", "空头"]:
    print(f"\n--- 周线{wd} ---")
    for lab in ["T-2(前2日)", "T-1(前1日)", "T(站上当天)"]:
        s = w[(w["wdir"] == wd) & (w["lab"] == lab)]
        print(f"  {lab:<12} {fmt(stat(s))}")

print("\n=== 君正：深超跌签名(位置超跌/低 + 决策线下 + 牛线下) ===")
deep_mask = (w["pos"].isin(["oversold", "low"])) & (w["decision"] == "below") & (w["bull"] == "below")
deep = w[deep_mask]
shallow = w[~deep_mask]
print(f"  深超跌买点      {fmt(stat(deep))}")
print(f"  非深超跌买点    {fmt(stat(shallow))}")

print("\n=== 君正：深超跌 + 雷达<0.5（最强过滤）===")
d2 = deep[deep["radar"] < 0.5]
print(f"  深超跌+雷达<0.5 {fmt(stat(d2))}")

print("\n=== 君正：深超跌 + 雷达>=0.5（对照）===")
d3 = deep[deep["radar"] >= 0.5]
print(f"  深超跌+雷达>=0.5 {fmt(stat(d3))}")

print("\n=== 雷达阈值扫描（深超跌内）：不同雷达上限的胜率 ===")
for thr in [0.3, 0.4, 0.5, 0.6, 0.7]:
    s = deep[deep["radar"] < thr]
    cells = "  ".join(f"{n}日:{(s[f'fwd{n}']>0).mean():.1%}" for n in HOLD if len(s))
    print(f"  雷达<{thr}: {cells}  (样本={len(s)})")
