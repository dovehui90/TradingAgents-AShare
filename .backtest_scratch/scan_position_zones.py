import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals_v3.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1

jun["prev_orbit"] = jun["orbit_status"].shift(1)
jun["is_cu"] = (jun["orbit_status"] == "cross_up") & (jun["prev_orbit"] != "cross_up")
bm = jun["is_cu"].shift(-1).fillna(False) | jun["is_cu"].shift(-2).fillna(False)
N = int(bm.sum())

below2 = jun["orbit_status"] == "below2"
w_s = jun["weekly_gs_status"].isin(["S", "S_zone"])
w_g = jun["weekly_gs_status"].isin(["G", "G_zone"])
gs_s = jun["gs_status"].isin(["S", "S_zone"])


def score(m):
    s = jun[m]
    nb = int(bm[m].sum())
    cells = [f"{n}日{(s[f'fwd{n}']>0).mean()*100:.0f}%/{s[f'fwd{n}'].mean()*100:+.1f}%" for n in HOLD]
    return f"命中{len(s):>3} 召回{nb/N*100:>3.0f}% 精度{nb/len(s)*100 if len(s) else 0:>3.0f}%  " + " ".join(cells)


# ============ 一、position 各档在深/浅回踩候选里的分布 ============
print("=" * 115)
print("【一】position 5 档在深/浅回踩候选里的分布 + 各档胜率")
print("=" * 115)
deep_cand = below2 & w_s & (jun["radar_wave"] < 0.45) & gs_s
shallow_cand = below2 & w_g
zones = [("超卖 oversold", "<20"), ("偏低 low", "20~40"), ("中性 neutral", "40~60"),
         ("偏高 high", "60~80"), ("超买 overbought", ">=80")]
for label, base in [("深回踩候选", deep_cand), ("浅回踩候选", shallow_cand)]:
    print(f"\n{label}:")
    for zn, _ in zones:
        zmap = {"超卖 oversold": "oversold", "偏低 low": "low", "中性 neutral": "neutral",
                "偏高 high": "high", "超买 overbought": "overbought"}
        m = base & (jun["position_zone"] == zmap[zn])
        s = jun[m]
        if len(s):
            print(f"    {zn:<18} n={len(s):>3}  3日{(s['fwd3']>0).mean()*100:.0f}%  10日{(s['fwd10']>0).mean()*100:.0f}%  含买点{int(bm[m].sum())}")

# ============ 二、深回踩：超卖档内 0-N 细分 ============
print("\n" + "=" * 115)
print("【二】深回踩（below2+周S+wave<0.45+gsS）超卖档内 position 0-N 回测")
print("=" * 115)
print("  （N 就是超卖档内要卡的连续数值上界）")
for pt in [5, 8, 10, 12, 15, 18, 20, 25, 30]:
    m = deep_cand & (jun["position_index"] < pt)
    print(f"  pos<{pt:<2} (0-{pt}) {score(m)}")

# ============ 三、浅回踩：偏低/中性档 数值区间回测 ============
print("\n" + "=" * 115)
print("【三】浅回踩（below2+周G）偏低/中性档 position 数值区间回测")
print("=" * 115)
print("  （浅回踩看偏低档 20-40 及延伸到中性档 40-60）")
for lo, hi in [(20, 40), (20, 50), (20, 60), (25, 40), (25, 50), (25, 60), (15, 40), (15, 50)]:
    m = shallow_cand & (jun["position_index"].between(lo, hi))
    print(f"  pos {lo}-{hi}: {score(m)}")

print("\n  （叠加逼线 orbit_dist>-3 后）")
for lo, hi in [(20, 40), (20, 50), (25, 50), (25, 60), (15, 50)]:
    m = shallow_cand & (jun["position_index"].between(lo, hi)) & (jun["orbit_dist"] > -3)
    print(f"  pos {lo}-{hi} + od>-3: {score(m)}")
