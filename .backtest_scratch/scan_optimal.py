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
N = int(bm.sum())  # ground truth 买点天数（含重复，与 recall_v2 一致用 sum）

below2 = jun["orbit_status"] == "below2"
w_s = jun["weekly_gs_status"].isin(["S", "S_zone"])
w_g = jun["weekly_gs_status"].isin(["G", "G_zone"])
trend_green = jun["trend_status"].isin(["green_hold", "to_green"])
trend_red = jun["trend_status"].isin(["red_hold", "to_red"])


def score(m):
    """返回一个 dict，含召回/精度/命中天各周期胜率均值。"""
    s = jun[m]
    n_buy = int(bm[m].sum())
    out = {
        "n_hit": len(s),
        "recall": n_buy / N * 100,
        "prec": n_buy / len(s) * 100 if len(s) else 0,
    }
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        out[f"w{n}"] = (r > 0).mean() * 100 if len(r) else np.nan
        out[f"m{n}"] = r.mean() * 100 if len(r) else np.nan
    return out


def fmt(r):
    cells = [f"{n}日{r[f'w{n}']:.0f}%/{r[f'm{n}']:+.1f}%" for n in HOLD]
    return f"命中{r['n_hit']:>3} 召回{r['recall']:>3.0f}% 精度{r['prec']:>3.0f}%  " + " ".join(cells)


# ============ 深回踩（周线空头 S/S_zone）网格扫描 ============
print("=" * 120)
print("【深回踩 · 周线空头】扫描 position × radar × trend × orbit_dist")
print("=" * 120)
deep_rows = []
for pos_thr in [20, 25, 30, 40, 99]:
    for wave_thr in [0.5, 0.6, 0.8, 1.0, 99]:
        for trend_name, trend_m in [("无", pd.Series(True, index=jun.index)),
                                    ("绿", trend_green), ("红", trend_red)]:
            for od_name, od_m in [("无", pd.Series(True, index=jun.index)),
                                  (">-3", jun["orbit_dist"] > -3),
                                  (">-2", jun["orbit_dist"] > -2),
                                  (">-1", jun["orbit_dist"] > -1)]:
                m = below2 & w_s & (jun["position_index"] < pos_thr) & (jun["radar_wave"] < wave_thr) & trend_m & od_m
                r = score(m)
                deep_rows.append((pos_thr, wave_thr, trend_name, od_name, r))

deep_df = pd.DataFrame([(a, b, c, d, *[e[k] for k in ["n_hit", "recall", "prec", "w1", "m1", "w3", "m3", "w5", "m5", "w10", "m10"]])
                        for a, b, c, d, e in deep_rows],
                       columns=["pos", "wave", "trend", "od", "n_hit", "recall", "prec", "w1", "m1", "w3", "m3", "w5", "m5", "w10", "m10"])
# 深回踩：命中天胜率优先（10日），召回次之。剔除命中太少的噪音组合
deep_df = deep_df[(deep_df["n_hit"] >= 10)].sort_values(["w10", "recall"], ascending=False)
print("  （按命中天 10日胜率 排序，命中>=10天）")
for _, row in deep_df.head(15).iterrows():
    print(f"  pos<{row['pos']:>2} wave<{row['wave']:>4} trend={row['trend']:<2} od={row['od']:<4} "
          f"命中{int(row['n_hit']):>3} 召回{row['recall']:>3.0f}% 精度{row['prec']:>3.0f}%  "
          f"1日{row['w1']:.0f}%/{row['m1']:+.1f}% 3日{row['w3']:.0f}%/{row['m3']:+.1f}% "
          f"5日{row['w5']:.0f}%/{row['m5']:+.1f}% 10日{row['w10']:.0f}%/{row['m10']:+.1f}%")

# ============ 浅回踩（周线多头 G/G_zone）网格扫描 ============
print()
print("=" * 120)
print("【浅回踩 · 周线多头】扫描 position区间 × radar × trend × orbit_dist")
print("=" * 120)
shallow_rows = []
for pos_lo, pos_hi in [(10, 40), (10, 50), (15, 40), (15, 50), (15, 60), (20, 40), (20, 50), (25, 50), (25, 60)]:
    for wave_thr in [0.8, 1.0, 1.5, 99]:
        for trend_name, trend_m in [("无", pd.Series(True, index=jun.index)),
                                    ("绿", trend_green)]:
            for od_name, od_m in [("无", pd.Series(True, index=jun.index)),
                                  (">-3", jun["orbit_dist"] > -3),
                                  (">-2", jun["orbit_dist"] > -2)]:
                m = below2 & w_g & (jun["position_index"].between(pos_lo, pos_hi)) & (jun["radar_wave"] < wave_thr) & trend_m & od_m
                r = score(m)
                shallow_rows.append((f"{pos_lo}-{pos_hi}", wave_thr, trend_name, od_name, r))

shallow_df = pd.DataFrame([(a, b, c, d, *[e[k] for k in ["n_hit", "recall", "prec", "w1", "m1", "w3", "m3", "w5", "m5", "w10", "m10"]])
                           for a, b, c, d, e in shallow_rows],
                          columns=["pos", "wave", "trend", "od", "n_hit", "recall", "prec", "w1", "m1", "w3", "m3", "w5", "m5", "w10", "m10"])
shallow_df = shallow_df[(shallow_df["n_hit"] >= 10)].sort_values(["w10", "recall"], ascending=False)
print("  （按命中天 10日胜率 排序，命中>=10天）")
for _, row in shallow_df.head(15).iterrows():
    print(f"  pos={row['pos']:<6} wave<{row['wave']:>4} trend={row['trend']:<2} od={row['od']:<4} "
          f"命中{int(row['n_hit']):>3} 召回{row['recall']:>3.0f}% 精度{row['prec']:>3.0f}%  "
          f"1日{row['w1']:.0f}%/{row['m1']:+.1f}% 3日{row['w3']:.0f}%/{row['m3']:+.1f}% "
          f"5日{row['w5']:.0f}%/{row['m5']:+.1f}% 10日{row['w10']:.0f}%/{row['m10']:+.1f}%")

# ============ 两签名合并的最优 ============
print()
print("=" * 120)
print("【合并】深回踩最优 ∪ 浅回踩最优")
print("=" * 120)
# 取两条各自 w10 最高的组合
deep_best = deep_df.iloc[0]
shallow_best = shallow_df.iloc[0]
m_deep = below2 & w_s & (jun["position_index"] < deep_best["pos"]) & (jun["radar_wave"] < deep_best["wave"])
if deep_best["trend"] != "无":
    m_deep = m_deep & (trend_green if deep_best["trend"] == "绿" else trend_red)
if deep_best["od"] != "无":
    m_deep = m_deep & (jun["orbit_dist"] > float(deep_best["od"][1:]))

lo, hi = map(int, shallow_best["pos"].split("-"))
m_shallow = below2 & w_g & (jun["position_index"].between(lo, hi)) & (jun["radar_wave"] < shallow_best["wave"])
if shallow_best["trend"] != "无":
    m_shallow = m_shallow & trend_green
if shallow_best["od"] != "无":
    m_shallow = m_shallow & (jun["orbit_dist"] > float(shallow_best["od"][1:]))

for name, m in [("深回踩最优", m_deep), ("浅回踩最优", m_shallow), ("合并", m_deep | m_shallow)]:
    r = score(m)
    print(f"  {name}: {fmt(r)}")
