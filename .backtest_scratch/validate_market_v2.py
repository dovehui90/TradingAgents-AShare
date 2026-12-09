"""全市场验证深回踩/浅回踩签名（含连续 position_index / orbit_dist）。

数据：/tmp/backtest_market_full.parquet（4204 只，含连续字段）。
签名（与 backtest_signatures.py 定稿一致）：
  深回踩 = below2 & 周线空头 & position_index<10 & radar_wave<0.45 & 日线GS空头
  浅回踩 = 周线多头 & position_index 10~50 & orbit_dist -3~0
"""
import pandas as pd
import numpy as np

HOLD = [1, 3, 5, 10]
df = pd.read_parquet("/tmp/backtest_market_full.parquet")
df = df.sort_values(["symbol", "date"]).reset_index(drop=True)

# 未来收益（point-in-time 前视，仅评估用）
for n in HOLD:
    df[f"fwd{n}"] = df.groupby("symbol")["price"].shift(-n) / df["price"] - 1

# 基础条件
below2 = df["orbit_status"] == "below2"
w_s = df["weekly_gs_status"].isin(["S", "S_zone"])
w_g = df["weekly_gs_status"].isin(["G", "G_zone"])
gs_s = df["gs_status"].isin(["S", "S_zone"])

deep = below2 & w_s & (df["position_index"] < 10) & (df["radar_wave"] < 0.45) & gs_s
shallow = w_g & (df["position_index"].between(10, 50)) & (df["orbit_dist"].between(-3, 0))


def report(m, label):
    s = df[m]
    total = len(s)
    if total == 0:
        print(f"  {label:<26} 无样本")
        return
    cells = []
    for n in HOLD:
        r = s[f"fwd{n}"].dropna()
        cells.append(f"{n}日 {(r>0).mean()*100:.0f}%/{r.mean()*100:+.1f}% (n={len(r)})")
    # 综合胜率
    any_win = s[[f"fwd{n}" for n in HOLD]].gt(0).any(axis=1)
    valid = s[[f"fwd{n}" for n in HOLD]].notna().any(axis=1)
    comb = any_win[valid].mean() * 100
    # 平均每只股票命中次数（看是否集中于少数股票）
    per_stock = s.groupby("symbol").size()
    n_stocks = len(per_stock)
    print(f"  {label:<26} 样本={total:>7} 股票数={n_stocks:>5} 综合胜={comb:.0f}%")
    print(f"      {' | '.join(cells)}")
    print(f"      平均每票命中 {per_stock.mean():.1f} 次，中位 {per_stock.median():.0f} 次")


print("=" * 110)
print("全市场验证：深回踩 / 浅回踩 定稿签名（4204 只股票，含连续 position_index / orbit_dist）")
print("=" * 110)
report(deep, "深回踩")
report(shallow, "浅回踩")
report(deep | shallow, "合并(深∪浅)")
print()

# 重叠检查
ov = (deep & shallow).sum()
print(f"深/浅重叠信号数: {int(ov)}")
print()

# 分方向核对：深回踩按 position 细分，看 <10 阈值在全市场的意义
print("=" * 110)
print("【深回踩】position 阈值在全市场普适性对比")
print("=" * 110)
base_deep = below2 & w_s & (df["radar_wave"] < 0.45) & gs_s
for pt in [10, 15, 20]:
    report(base_deep & (df["position_index"] < pt), f"deep pos<{pt}")
print()

print("=" * 110)
print("【浅回踩】orbit_dist 区间在全市场普适性对比")
print("=" * 110)
base_sh = w_g & (df["position_index"].between(10, 50))
for lo, hi in [(-3, 0), (-5, 0), (-3, 2), (0, 5)]:
    report(base_sh & (df["orbit_dist"].between(lo, hi)), f"shallow od[{lo},{hi}]")
