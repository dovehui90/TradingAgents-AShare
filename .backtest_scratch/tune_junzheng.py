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


def run_combos(sub, dims, min_n=8, top=25):
    """对 sub（某周线方向）枚举 dims 笛卡尔积，返回按 3日胜率排序的 top 组合。
    dims: list[(name, [values])]，value=None 表示该维度不约束。"""
    names = [d[0] for d in dims]
    results = []
    for combo in itertools.product(*[d[1] for d in dims]):
        m = pd.Series(True, index=sub.index)
        for name, val in zip(names, combo):
            if val is None:
                continue
            m &= sub[name] == val
        s = sub[m]
        if len(s) < min_n:
            continue
        st = stat(s)
        results.append((combo, st))
    results.sort(key=lambda x: -x[1][3])  # 3日胜率降序
    return results


# ============ A. 单维度边际 ============
print("=" * 100)
print("【A】单维度边际（分周线方向，全周期 1/3/5/10）")
print("=" * 100)

for wd in ["多头", "空头"]:
    sub = jun[jun["wdir"] == wd]
    print(f"\n######## 周线{wd}  (总样本 {len(sub)}) ########")
    for col, vals in [
        ("position_zone", ["oversold", "low", "neutral", "high", "overbought"]),
        ("decision_status", ["above", "below"]),
        ("bull_status", ["above", "below"]),
        ("gs_status", ["G", "G_zone", "S", "S_zone"]),
        ("trend_status", ["to_red", "red_hold", "to_green", "green_hold"]),
    ]:
        for v in vals:
            s = sub[sub[col] == v]
            if len(s) < 5:
                continue
            print(f"  {col}={v:<12} {fmt(stat(s))}")
    # radar 阈值扫描
    print(f"  {'radar 阈值':<14}")
    for thr in [0.3, 0.5, 0.7, 1.0, 1.5, 2.0]:
        s = sub[sub["radar_wave"] < thr]
        if len(s) < 5:
            continue
        print(f"    radar<{thr:<4} {fmt(stat(s))}")
