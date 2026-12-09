import pandas as pd

df = pd.read_parquet("/Users/luhui/Desktop/AI_project/TradingAgents-AShare/.backtest_scratch/two_stocks_signals.parquet")
jun = df[df["name"] == "君正股份"].sort_values("date").reset_index(drop=True)
for n in [1, 3, 5, 10]:
    jun[f"fwd{n}"] = jun["price"].shift(-n) / jun["price"] - 1

jun["prev_orbit"] = jun["orbit_status"].shift(1)
jun["is_cu"] = (jun["orbit_status"] == "cross_up") & (jun["prev_orbit"] != "cross_up")

def wdir(v):
    return "多头" if v in ("G", "G_zone") else ("空头" if v in ("S", "S_zone") else "无")

jun["wdir"] = jun["weekly_gs_status"].map(wdir)

# 找出所有 cross_up 事件日
cu_idx = jun.index[jun["is_cu"]].tolist()
print(f"君正股份 近2年共 {len(cu_idx)} 次「刚站上轨道线(cross_up)」事件\n")

COLS = ["date", "price", "position_zone", "decision_status", "bull_status",
        "orbit_status", "gs_status", "trend_status", "radar_wave", "weekly_gs_status", "wdir"]

for i in cu_idx:
    t = jun.loc[i, "date"]
    print(f"◆ 事件日 T = {t}  (周线{jun.loc[i,'wdir']})")
    for off, lab in [(-2, "T-2"), (-1, "T-1"), (0, "T(站上当天)")]:
        k = i + off
        if k < 0 or k >= len(jun):
            continue
        r = jun.loc[k]
        print(f"  {lab} {r['date']}: pos={r['position_zone']:<8} 决策={r['decision_status']:<6} 牛={r['bull_status']:<6} "
              f"轨道={r['orbit_status']:<9} 日GS={str(r['gs_status']):<7} 趋势={r['trend_status']:<10} "
              f"雷达={r['radar_wave']:<4} 周GS={r['weekly_gs_status']} | 未来3日={r['fwd3']:+.1%} 5日={r['fwd5']:+.1%} 10日={r['fwd10']:+.1%}")
    print()
