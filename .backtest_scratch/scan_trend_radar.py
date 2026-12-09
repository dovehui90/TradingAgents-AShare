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


TRENDS = {
    "无": pd.Series(True, index=jun.index),
    "绿": jun["trend_status"].isin(["green_hold", "to_green"]),
    "红": jun["trend_status"].isin(["red_hold", "to_red"]),
}

# 先看：趋势状态在深/浅回踩候选日里的分布
print("=" * 110)
print("【任务1】趋势(trend_status)到底有没有区分度 —— 候选日里的分布")
print("=" * 110)
for label, m_base in [("深回踩候选 pos<25", below2 & w_s & (jun["position_index"] < 25)),
                      ("浅回踩候选 pos25-50", below2 & w_g & (jun["position_index"].between(25, 50)))]:
    sub = jun[m_base]
    print(f"\n{label}: 共 {len(sub)} 天")
    for tv in ["green_hold", "to_green", "red_hold", "to_red"]:
        s = sub[sub["trend_status"] == tv]
        if len(s):
            r = score(jun.index.isin(s.index))
            print(f"    trend={tv:<11} n={len(s):>3}  3日{round((s['fwd3']>0).mean()*100):>2.0f}%  10日{round((s['fwd10']>0).mean()*100):>2.0f}%")

print("\n" + "=" * 110)
print("【任务1】趋势作为筛选条件，加 vs 不加 的增量（固定其他参数）")
print("=" * 110)
# 深回踩：固定 pos<25 & wave<0.8，对比趋势三档
print("\n深回踩（pos<25 & wave<0.8）：")
for tn in ["无", "绿", "红"]:
    m = below2 & w_s & (jun["position_index"] < 25) & (jun["radar_wave"] < 0.8) & TRENDS[tn]
    print(f"  trend={tn}: {fmt(score(m))}")

# 浅回踩：固定 pos 25-50，对比趋势三档
print("\n浅回踩（pos 25-50）：")
for tn in ["无", "绿", "红"]:
    m = below2 & w_g & (jun["position_index"].between(25, 50)) & TRENDS[tn]
    print(f"  trend={tn}: {fmt(score(m))}")

print("\n" + "=" * 110)
print("【任务2】深回踩 雷达阈值细扫（0.35/0.4/0.45/0.5/0.6/0.8/1.0）")
print("=" * 110)
for pos_thr in [20, 25, 30]:
    print(f"\n深回踩 pos<{pos_thr}（趋势=无）：")
    for wt in [0.35, 0.4, 0.45, 0.5, 0.6, 0.8, 1.0]:
        m = below2 & w_s & (jun["position_index"] < pos_thr) & (jun["radar_wave"] < wt)
        print(f"  wave<{wt:<4} {fmt(score(m))}")

print("\n" + "=" * 110)
print("【任务2】深回踩 雷达<0.45 叠加 趋势/逼线 的细调")
print("=" * 110)
for tn in ["无", "绿"]:
    for od_name, od_m in [("无", pd.Series(True, index=jun.index)), (">-3", jun["orbit_dist"] > -3)]:
        m = below2 & w_s & (jun["position_index"] < 25) & (jun["radar_wave"] < 0.45) & TRENDS[tn] & od_m
        print(f"  pos<25 wave<0.45 trend={tn} od={od_name}: {fmt(score(m))}")
