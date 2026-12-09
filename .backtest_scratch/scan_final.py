import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals_v3.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1

jun["prev_orbit"] = jun["orbit_status"].shift(1)
jun["is_cu"] = (jun["orbit_status"] == "cross_up") & (jun["prev_orbit"] != "cross_up")
jun["bc1"] = jun["is_cu"].shift(-1)
jun["bc2"] = jun["is_cu"].shift(-2)
bm = jun["bc1"].fillna(False) | jun["bc2"].fillna(False)
N = int(bm.sum())

below2 = jun["orbit_status"] == "below2"
w_s = jun["weekly_gs_status"].isin(["S", "S_zone"])
w_g = jun["weekly_gs_status"].isin(["G", "G_zone"])
gs_s = jun["gs_status"].isin(["S", "S_zone"])
gs_g = jun["gs_status"].isin(["G", "G_zone"])


def score(m):
    s = jun[m]
    n_buy = int(bm[m].sum())
    out = {"n": len(s), "recall": n_buy / N * 100, "prec": n_buy / len(s) * 100 if len(s) else 0}
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        out[f"w{n}"] = (r > 0).mean() * 100 if len(r) else np.nan
        out[f"m{n}"] = r.mean() * 100 if len(r) else np.nan
    return out


def fmt(r):
    return (f"命中{r['n']:>3} 召回{r['recall']:>3.0f}% 精度{r['prec']:>3.0f}%  "
            f"1日{r['w1']:.0f}%/{r['m1']:+.1f}% 3日{r['w3']:.0f}%/{r['m3']:+.1f}% "
            f"5日{r['w5']:.0f}%/{r['m5']:+.1f}% 10日{r['w10']:.0f}%/{r['m10']:+.1f}%")


print("=" * 115)
print("【深回踩】组合定稿测试")
print("=" * 115)
deep_combos = [
    ("pos<30 & wave<0.45 & gs空头", below2 & w_s & (jun["position_index"] < 30) & (jun["radar_wave"] < 0.45) & gs_s),
    ("pos<30 & wave<0.45 & gs空头 & od<-5", below2 & w_s & (jun["position_index"] < 30) & (jun["radar_wave"] < 0.45) & gs_s & (jun["orbit_dist"] < -5)),
    ("pos<30 & wave<0.45 & gs空头 & od<-8", below2 & w_s & (jun["position_index"] < 30) & (jun["radar_wave"] < 0.45) & gs_s & (jun["orbit_dist"] < -8)),
    ("pos<30 & wave<0.45 & gs空头 & 当日跌", below2 & w_s & (jun["position_index"] < 30) & (jun["radar_wave"] < 0.45) & gs_s & (jun["change_pct"] < 0)),
    # 放宽位置，看 gs空头 是否让 position 阈值可以放开
    ("pos<40 & wave<0.45 & gs空头", below2 & w_s & (jun["position_index"] < 40) & (jun["radar_wave"] < 0.45) & gs_s),
    ("pos<40 & wave<0.6 & gs空头", below2 & w_s & (jun["position_index"] < 40) & (jun["radar_wave"] < 0.6) & gs_s),
]
for name, m in deep_combos:
    print(f"  {name:<40} {fmt(score(m))}")

print("\n" + "=" * 115)
print("【浅回踩】组合定稿测试")
print("=" * 115)
shallow_combos = [
    ("pos25-50", below2 & w_g & (jun["position_index"].between(25, 50))),
    ("pos25-50 & od>-3", below2 & w_g & (jun["position_index"].between(25, 50)) & (jun["orbit_dist"] > -3)),
    ("pos25-50 & gs空头", below2 & w_g & (jun["position_index"].between(25, 50)) & gs_s),
    ("pos25-50 & gs空头 & od>-3", below2 & w_g & (jun["position_index"].between(25, 50)) & gs_s & (jun["orbit_dist"] > -3)),
    ("pos25-50 & 当日止跌", below2 & w_g & (jun["position_index"].between(25, 50)) & (jun["change_pct"] >= 0)),
    ("pos25-50 & od>-3 & 当日止跌", below2 & w_g & (jun["position_index"].between(25, 50)) & (jun["orbit_dist"] > -3) & (jun["change_pct"] >= 0)),
    ("pos15-60 & od>-3", below2 & w_g & (jun["position_index"].between(15, 60)) & (jun["orbit_dist"] > -3)),
]
for name, m in shallow_combos:
    print(f"  {name:<34} {fmt(score(m))}")

print("\n" + "=" * 115)
print("【合并】两签名最终组合")
print("=" * 115)
m_deep = below2 & w_s & (jun["position_index"] < 30) & (jun["radar_wave"] < 0.45) & gs_s
m_shallow = below2 & w_g & (jun["position_index"].between(25, 50)) & (jun["orbit_dist"] > -3)
for name, m in [("深回踩定稿", m_deep), ("浅回踩定稿", m_shallow), ("合并", m_deep | m_shallow)]:
    print(f"  {name}: {fmt(score(m))}")

# 深回踩「日线gs空头」为什么强——检查被剔除的 gs多头 日子
print("\n" + "=" * 115)
print("【验证】深回踩候选里 gs多头(G/G_zone) 的日子，是不是坏样本？")
print("=" * 115)
cand = below2 & w_s & (jun["position_index"] < 30) & (jun["radar_wave"] < 0.45)
bad = cand & gs_g
print(f"  gs多头 候选日: {int(bad.sum())} 天，其中买点 {int((bad & bm).sum())} 个")
s = jun[bad]
if len(s):
    print(f"  这些日子 3日{(s['fwd3']>0).mean()*100:.0f}% 10日{(s['fwd10']>0).mean()*100:.0f}% 10日均值{s['fwd10'].mean()*100:+.1f}%")
