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

# 新增维度
jun["radar_golden"] = jun["radar_wave"] > jun["radar_avg"]            # 主力线上穿平均线（金叉）
jun["radar_above_retail"] = jun["radar_wave"] > jun["radar_retail"]   # 主力线上穿散户线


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


def try_stack(base, label, cond_dict):
    """在 base mask 上逐维度叠加，打印增量。"""
    print(f"\n--- {label}：基础 {fmt(score(base))}")
    for cname, cond in cond_dict.items():
        m = base & cond
        print(f"  + {cname:<30} {fmt(score(m))}")


# ================= 深回踩 基础 =================
deep_base = below2 & w_s & (jun["position_index"] < 30) & (jun["radar_wave"] < 0.45)
print("=" * 115)
print("【深回踩】基础 pos<30 & wave<0.45，叠加新维度")
print("=" * 115)

try_stack(deep_base, "深回踩", {
    "radar金叉(主力>均线)": jun["radar_golden"],
    "radar死叉(主力<均线)": ~jun["radar_golden"],
    "主力>散户线": jun["radar_above_retail"],
    "bull_status=below(牛线下)": jun["bull_status"] == "below",
    "bull_status=above(牛线上)": jun["bull_status"] == "above",
    "日线gs空头(S/S_zone)": jun["gs_status"].isin(["S", "S_zone"]),
    "日线gs多头(G/G_zone)": jun["gs_status"].isin(["G", "G_zone"]),
    "当日下跌 change_pct<0": jun["change_pct"] < 0,
    "当日止跌 change_pct>=0": jun["change_pct"] >= 0,
    "跌透 orbit_dist<-5": jun["orbit_dist"] < -5,
    "跌透 orbit_dist<-8": jun["orbit_dist"] < -8,
})

# ================= 浅回踩 基础 =================
shallow_base = below2 & w_g & (jun["position_index"].between(25, 50))
print("\n" + "=" * 115)
print("【浅回踩】基础 pos 25-50，叠加新维度")
print("=" * 115)

try_stack(shallow_base, "浅回踩", {
    "radar金叉(主力>均线)": jun["radar_golden"],
    "radar死叉(主力<均线)": ~jun["radar_golden"],
    "主力>散户线": jun["radar_above_retail"],
    "bull_status=below(牛线下)": jun["bull_status"] == "below",
    "bull_status=above(牛线上)": jun["bull_status"] == "above",
    "日线gs空头(S/S_zone)": jun["gs_status"].isin(["S", "S_zone"]),
    "日线gs多头(G/G_zone)": jun["gs_status"].isin(["G", "G_zone"]),
    "当日下跌 change_pct<0": jun["change_pct"] < 0,
    "当日止跌 change_pct>=0": jun["change_pct"] >= 0,
    "逼线 orbit_dist>-3": jun["orbit_dist"] > -3,
    "逼线 orbit_dist>-2": jun["orbit_dist"] > -2,
})

# ================= 新维度本身在买点里的分布 =================
print("\n" + "=" * 115)
print("【参考】50个买点里各新维度的分布（看哪个维度天然聚拢好买点）")
print("=" * 115)
buy = jun[bm]
for cname, cond in {
    "radar金叉": jun["radar_golden"],
    "bull=below": jun["bull_status"] == "below",
    "bull=above": jun["bull_status"] == "above",
    "日线gs空头": jun["gs_status"].isin(["S", "S_zone"]),
    "日线gs多头": jun["gs_status"].isin(["G", "G_zone"]),
    "当日跌 change<0": jun["change_pct"] < 0,
    "当日涨 change>=0": jun["change_pct"] >= 0,
}.items():
    sub = buy[cond]
    if len(sub):
        r = score(jun.index.isin(sub.index))
        print(f"  {cname:<18} 买点占比 {len(sub)}/{len(buy)}  {fmt(r)}")
