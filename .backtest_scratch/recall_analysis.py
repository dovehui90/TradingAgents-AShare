import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals_v3.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in HOLD:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1

jun["prev_orbit"] = jun["orbit_status"].shift(1)
jun["is_cu"] = (jun["orbit_status"] == "cross_up") & (jun["prev_orbit"] != "cross_up")
jun["before_cu1"] = jun["is_cu"].shift(-1)
jun["before_cu2"] = jun["is_cu"].shift(-2)

# ground truth：50 个「前1-2日」买点
buy_mask = (jun["before_cu1"].fillna(False) | jun["before_cu2"].fillna(False))
buy = jun[buy_mask].drop_duplicates(subset=["date"])
N = len(buy)
print(f"ground truth 买点总数 = {N}\n")

# 先看：这50个买点本身，按「深超跌 vs 浅回踩」能天然分成几类？
buy["deep"] = (buy["position_index"] < 20) & (buy["radar_wave"] < 0.6)
print(f"50个买点中，'深超跌'(pos<20 & wave<0.6) = {int(buy['deep'].sum())} 个")
print(f"50个买点中，'非深超跌'(浅回踩) = {int((~buy['deep']).sum())} 个\n")

# 完整筛选条件（point-in-time）
def sig_names():
    return [
        ("① 轨道线下方 below2", jun["orbit_status"] == "below2"),
        ("② 位置 pos<20", jun["position_index"] < 20),
        ("③ 雷达 wave<0.6", jun["radar_wave"] < 0.6),
        ("④ 趋势 转绿(green_hold/to_green)", jun["trend_status"].isin(["green_hold", "to_green"])),
        ("⑤ 日GS 空头区 S_zone/S", jun["gs_status"].isin(["S_zone", "S"])),
        ("⑥ 周线空头 S/S_zone", jun["weekly_gs_status"].isin(["S", "S_zone"])),
    ]

print("=" * 90)
print("逐步叠加条件：看召回率(recall) 与 精度(precision) 变化")
print("=" * 90)
print(f"{'累计条件':<44} {'命中天':>5} {'含买点':>5} {'召回':>5} {'精度':>5}  命中天未来收益")
m = pd.Series(True, index=jun.index)
desc = "无"
for name, cond in sig_names():
    m = m & cond
    s = jun[m]
    n_buy = int(buy_mask[m].sum())
    recall = n_buy / N * 100
    prec = n_buy / len(s) * 100 if len(s) else 0
    # 命中天（含买点+非买点）的整体未来收益
    cells = []
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        cells.append(f"{n}日{(r>0).mean():.0%}")
    print(f"{name:<44} {len(s):>5} {n_buy:>5} {recall:>4.0f}% {prec:>4.0f}%  {'/'.join(cells)}")

print("\n" + "=" * 90)
print("反向：用「周线多头浅回踩」签名（另一形态）测召回")
print("=" * 90)
m2 = (
    (jun["orbit_status"] == "below2")
    & (jun["weekly_gs_status"].isin(["G", "G_zone"]))
    & (jun["position_index"].between(15, 60))          # 浅位置（非深超跌）
    & (jun["decision_status"] == "below")              # 回踩决策线
)
s = jun[m2]
n_buy = int(buy_mask[m2].sum())
print(f"周线多头+below2+pos15-60+decision below: 命中{len(s)}天 含买点{n_buy}个 召回{n_buy/N*100:.0f}% 精度{n_buy/len(s)*100 if len(s) else 0:.0f}%")

print("\n" + "=" * 90)
print("两个签名合并（深超跌 ∪ 浅回踩）的召回")
print("=" * 90)
m_deep = (
    (jun["orbit_status"] == "below2")
    & (jun["position_index"] < 20)
    & (jun["radar_wave"] < 0.6)
    & (jun["trend_status"].isin(["green_hold", "to_green"]))
)
m_shallow = m2
m_union = m_deep | m_shallow
s = jun[m_union]
n_buy = int(buy_mask[m_union].sum())
print(f"合并签名: 命中{len(s)}天 含买点{n_buy}个 召回{n_buy/N*100:.0f}% 精度{n_buy/len(s)*100 if len(s) else 0:.0f}%")

# 看看还没被命中的买点长啥样
hit = set(jun[m_union]["date"])
missed = buy[~buy["date"].isin(hit)]
print(f"\n未命中的买点 {len(missed)} 个，它们的形态：")
if len(missed):
    print(missed[["date", "position_zone", "position_index", "radar_wave", "weekly_gs_status", "trend_status", "gs_status", "orbit_dist"]].to_string(index=False))
