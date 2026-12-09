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


# 维度定义：value=None 表示不限；radar 用 (None|上限) 表达
DIMS = [
    ("position_zone", ["oversold", "low", "neutral", "high", "overbought", None]),
    ("decision_status", ["below", "above", None]),
    ("bull_status", ["below", "above", None]),
    ("trend_status", ["to_red", "red_hold", "to_green", "green_hold", None]),
    ("gs_status", ["G", "G_zone", "S", "S_zone", None]),
    ("radar_max", [0.5, 1.0, 1.5, None]),
]


def search(sub, min_n, sort_key, top):
    rows = []
    names = [d[0] for d in DIMS]
    for combo in itertools.product(*[d[1] for d in DIMS]):
        m = pd.Series(True, index=sub.index)
        desc_parts = []
        for name, val in zip(names, combo):
            if name == "radar_max":
                if val is not None:
                    m &= sub["radar_wave"] < val
                    desc_parts.append(f"radar<{val}")
            elif val is not None:
                m &= sub[name] == val
                desc_parts.append(f"{name}={val}")
        s = sub[m]
        if len(s) < min_n:
            continue
        st = stat(s)
        desc = " & ".join(desc_parts) if desc_parts else "无过滤"
        rows.append((desc, st))
    rows.sort(key=lambda r: (-r[1][sort_key], -r[1]["n"]))
    return rows


def report(rows, label, sort_key, top):
    print(f"\n--- {label}（按{sort_key}日胜率排序，top{top}）---")
    for desc, st in rows[:top]:
        print(f"  {desc:<52} {fmt(st)}")


for wd in ["多头", "空头"]:
    sub = jun[jun["wdir"] == wd]
    print("=" * 110)
    print(f"【周线{wd}】全笛卡尔积搜索 (总样本 {len(sub)}，min_n=8)")
    print("=" * 110)
    rows = search(sub, min_n=8, sort_key=3, top=30)
    report(rows, f"周线{wd} 按3日胜率", 3, 30)
    report(rows, f"周线{wd} 按5日胜率", 5, 20)
    report(rows, f"周线{wd} 按10日胜率", 10, 20)
