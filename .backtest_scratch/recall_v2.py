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
buy = jun[bm].drop_duplicates(subset=["date"])
N = len(buy)


def metrics(m, label):
    s = jun[m]
    n_buy = int(bm[m].sum())
    recall = n_buy / N * 100
    prec = n_buy / len(s) * 100 if len(s) else 0
    # 命中天（含买点+非买点）未来收益
    cells = []
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        cells.append(f"{n}日{(r>0).mean():.0%}/{r.mean():+.1%}")
    print(f"  {label:<40} 命中{len(s):>4} 召回{recall:>4.0f}% 精度{prec:>3.0f}%  {' '.join(cells)}")


below2 = jun["orbit_status"] == "below2"
w_s = jun["weekly_gs_status"].isin(["S", "S_zone"])
w_g = jun["weekly_gs_status"].isin(["G", "G_zone"])
trend_green = jun["trend_status"].isin(["green_hold", "to_green"])

print("=" * 110)
print("【深超跌签名（周线空头）】去掉 decision 后，扫 position / radar 阈值")
print("=" * 110)
for pos_thr in [20, 25, 30, 40]:
    for wave_thr in [0.6, 0.8, 1.0]:
        m = below2 & w_s & (jun["position_index"] < pos_thr) & (jun["radar_wave"] < wave_thr) & trend_green
        metrics(m, f"pos<{pos_thr} & wave<{wave_thr} & trend绿")

print()
print("=" * 110)
print("【浅回踩签名（周线多头）】去掉 decision 后，扫 position 阈值")
print("=" * 110)
for pos_lo in [15, 20, 25]:
    for pos_hi in [40, 50, 60]:
        m = below2 & w_g & (jun["position_index"].between(pos_lo, pos_hi))
        metrics(m, f"pos {pos_lo}-{pos_hi}")

print()
print("=" * 110)
print("【最优两签名合并】")
print("=" * 110)
# 深超跌最优 + 浅回踩最优 合并
m_deep = below2 & w_s & (jun["position_index"] < 30) & (jun["radar_wave"] < 0.8) & trend_green
m_shallow = below2 & w_g & (jun["position_index"].between(15, 60))
for name, m in [("深超跌", m_deep), ("浅回踩", m_shallow), ("合并", m_deep | m_shallow)]:
    metrics(m, name)

print()
print("=" * 110)
print("【反向验证：只保留「有区分度」的维度(周线+position+radar+trend)，不要 decision/bull】")
print("=" * 110)
# 一个统一签名（不分方向），只用 position + radar + trend + below2
for pos_thr in [20, 30, 40]:
    m = below2 & (jun["position_index"] < pos_thr) & (jun["radar_wave"] < 0.8) & trend_green
    metrics(m, f"不分方向 pos<{pos_thr} & wave<0.8 & trend绿")
