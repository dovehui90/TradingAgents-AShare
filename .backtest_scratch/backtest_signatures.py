import sys
import pandas as pd
import numpy as np

# ==================== 可配置区 ====================
DATA = "/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/taichen_signals.parquet"
NAME = "太辰光"
HOLD = [1, 3, 5, 10]
# =================================================

df = pd.read_parquet(DATA)
jun = df[df["name"] == NAME].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1

# ---- 基础条件 ----
below2 = jun["orbit_status"] == "below2"
w_s = jun["weekly_gs_status"].isin(["S", "S_zone"])
w_g = jun["weekly_gs_status"].isin(["G", "G_zone"])
gs_s = jun["gs_status"].isin(["S", "S_zone"])

# ---- 两条定稿签名（君正调优所得）----
SIGNATURES = {
    "深回踩": below2 & w_s & (jun["position_index"] < 10) & (jun["radar_wave"] < 0.45) & gs_s,
    "浅回踩": w_g & (jun["position_index"].between(10, 50)) & (jun["orbit_dist"].between(-3, 0)),
}


def winrate_report(s):
    print(f"  汇总（{len(s)} 个买点）:")
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        if len(r):
            print(f"    {n}日: 胜率 {(r>0).mean()*100:.0f}% ({int((r>0).sum())}/{len(r)})  均值 {r.mean()*100:+.1f}%")


def detail_report(sig_name, m):
    s = jun[m].copy()
    print(f"\n{'='*100}")
    print(f"【{sig_name}】{NAME} 共 {len(s)} 个买入信号，逐笔明细：")
    print(f"{'='*100}")
    if len(s) == 0:
        print("  （无信号）")
        return s
    for _, r in s.iterrows():
        cells = [f"{r['date']} 买入价 {r['price']:.2f}  pos={r['position_index']:.1f}  wave={r['radar_wave']:.2f}  od={r['orbit_dist']:.1f}%"]
        for n in HOLD:
            ret = r[f"fwd{n}"]
            if pd.isna(ret):
                cells.append(f"{n}日 --")
            else:
                mark = "胜" if ret > 0 else "负"
                cells.append(f"{n}日{ret*100:+.1f}%[{mark}]")
        print("  " + " | ".join(cells))
    winrate_report(s)
    return s


for sig_name, m in SIGNATURES.items():
    detail_report(sig_name, m)

# ---- 合并签名 ----
m_union = SIGNATURES["深回踩"] | SIGNATURES["浅回踩"]
detail_report("合并(深∪浅)", m_union)

# ---- 深/浅重叠检查 ----
overlap = SIGNATURES["深回踩"] & SIGNATURES["浅回踩"]
print(f"\n深/浅重叠信号数: {int(overlap.sum())}")
