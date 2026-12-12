"""箱体震荡 / 波段形态指标：附件 yangdang_screener.py v3 的 14 指标全序列快照。

用于选股神器「箱体震荡股池」策略（纯观察池）。与旧版 480 日滚动的振幅/效率比/漂移不同，
v3 口径定义的是「可以放心做波段、不用担心突然变成长期单边下跌」的票，14 个指标在整段
历史上一次性算出（snapshot，非逐日滚动）：
- box_slope      中轴斜率（对数收盘价线性回归年化 %），-8~+25 表横盘/缓升
- box_r2         趋势强度 R²（<0.5 表震荡）
- box_ratio      箱体宽度 hi/lo（1.5~3.5）
- box_vol        年化波动率 %（45~85，波动要大）
- box_mdd        最大回撤 %（-65~-30，回撤深但有界）
- box_above250   MA250 上方天数占比 %（15~75）
- box_lift       底部抬高：近 120 日最低 ÷ 全段最低（≥1.04 表底部不创新低）
- box_touch_top/bot  箱顶/箱底被触及次数（≥3，上下沿反复摸）
- box_amt60      近 60 日均成交额（亿，≥0.8）
- box_s120       近 120 日年化斜率 %（≥-12，当前不单边下跌）
- box_dd4        近 120 日最大回撤 %（≥-36）
- box_negr       滚动 120 日窗口年化斜率 < -15% 的占比 %（≤38，很少长时间单边跌）
- box_low_center 低点重心比：近 5 个 swing low 均值 ÷ 前 5 个（≥0.93，底部不下移）
- box_position   当前价在箱体内位置 0~100（0=箱底，100=箱顶）

低点重心比（low_center）是本方法识别「单边下跌基因」最直接的指标——它回答的不是
「底部有没有比两年前高」，而是「底部是不是还在往下走」：近 5 个 swing low 重心比
前 5 个低 7% 以上（<0.93）直接判为底部下移。示例票 日发 1.07/风语筑 1.22/百纳 1.00，
问题票 长盈精密 0.74/弘信电子 0.85/格林美 0.86。
"""
import numpy as np
import pandas as pd

# swing low 提取窗口：相邻低点至少间隔 20 个交易日（过滤密集伪低点）
_SWING_W = 20

# 空结果模板（数据不足时返回全 None，调用方判空）
_EMPTY = [
    "box_slope", "box_r2", "box_ratio", "box_vol", "box_mdd", "box_above250",
    "box_lift", "box_touch_top", "box_touch_bot", "box_amt60", "box_s120",
    "box_dd4", "box_negr", "box_low_center", "box_position",
]


def _annualized_log_slope(y: np.ndarray) -> float:
    """整段对数序列的 OLS 斜率年化 %（x 为 0..n-1）。"""
    n = len(y)
    if n < 2:
        return np.nan
    x = np.arange(n, dtype=float)
    k, _b = np.polyfit(x, y, 1)
    return float((np.exp(k * 250) - 1) * 100)


def _r2(y: np.ndarray, k: float, b: float) -> float:
    """对数线性回归的 R²（趋势强度，越低越震荡）。"""
    x = np.arange(len(y), dtype=float)
    y_hat = k * x + b
    ss_res = float(((y - y_hat) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0


def _swing_low_center(c: np.ndarray, w: int = _SWING_W) -> float:
    """近 5 个 swing low 均值 ÷ 前 5 个 swing low 均值。

    用「窗口内 argmin + 跳跃前进」提取 swing low：只有落在窗口内部（不在两端）的最低点
    才算一个 swing low，找到后跳过该点，保证相邻低点至少间隔 w 个交易日。这样在持续
    下跌段里只会识别到真正的转折低点，不会被密集伪低点拉低均值。
    """
    n = len(c)
    if n < w * 2:
        return np.nan
    lows: list = []
    i = 0
    while i < n - w:
        j = int(np.argmin(c[i:i + w]))
        if 0 < j < w - 1:
            lows.append(float(c[i + j]))
            i += j + 1
        else:
            i += 1
    if len(lows) < 10:
        return np.nan
    return float(np.mean(lows[-5:]) / np.mean(lows[-10:-5]))


def _negr(y: np.ndarray, w: int = 120, threshold: float = -15.0) -> float:
    """滚动 w 日窗口年化斜率 < threshold 的占比 %（整段序列，一次性算）。"""
    n = len(y)
    if n < w:
        return 0.0
    from numpy.lib.stride_tricks import sliding_window_view

    W = sliding_window_view(y, w)
    xc = np.arange(w, dtype=float) - (w - 1) / 2.0
    ks = (W * xc).sum(axis=1) / (xc ** 2).sum()
    ann = (np.exp(ks * 250) - 1) * 100
    return float((ann < threshold).mean() * 100)


def compute_box_metrics(df: pd.DataFrame) -> dict:
    """按 v3 口径在整段历史（df 全部 K 线）上算出 15 个箱体/波段字段，返回单行 dict。

    入参 df 须含 close/high/low/amount 列（amount 单位千元，同 tushare daily）。
    无未来函数概念：本就是静态形态快照，供「今天长什么样」的观察池筛选，非回测信号。
    """
    c = df["close"].astype(float).values
    n = len(c)
    if n < 2 or (c <= 0).any():
        return {k: None for k in _EMPTY}

    amt = df["amount"].astype(float).values if "amount" in df.columns else np.full(n, np.nan)

    # 成交额口径归一化到「千元」：K 线缓存混用了两种数据源——
    #   tushare：volume 手 / amount 千元 → amount/(volume*close) ≈ 0.1
    #   东财/akshare：volume 股 / amount 元 → 比值 ≈ 1.0
    # 用全序列中位比值判定；若为「元」口径则 /1000 归一到千元，保证 amt60 统一为亿元。
    if "volume" in df.columns and "amount" in df.columns:
        vol = df["volume"].astype(float).values
        with np.errstate(divide="ignore", invalid="ignore"):
            _ratio = amt / (vol * c)
        _med = float(np.nanmedian(_ratio))
        if np.isfinite(_med) and _med > 0.5:
            amt = amt / 1000.0

    # 年化波动率 / 最大回撤
    ret = np.diff(np.log(c))
    vol = float(ret.std() * np.sqrt(250) * 100)
    peak = np.maximum.accumulate(c)
    mdd = float((c / peak - 1).min() * 100)

    # 中轴斜率 / 趋势强度 R²（对数回归）
    x = np.arange(n, dtype=float)
    y = np.log(c)
    k, b = np.polyfit(x, y, 1)
    slope = float((np.exp(k * 250) - 1) * 100)
    r2 = _r2(y, k, b)

    # MA250 上方占比
    ma250 = pd.Series(c).rolling(250).mean().values
    valid = ~np.isnan(ma250)
    above250 = float((c[valid] > ma250[valid]).mean() * 100) if valid.any() else np.nan

    # 箱体宽度 / 底部抬高
    hi, lo = float(c.max()), float(c.min())
    ratio = hi / lo if lo > 0 else np.inf
    lo120 = float(c[-120:].min()) if n >= 120 else lo
    lift = lo120 / lo if lo > 0 else 1.0

    # 箱顶/箱底触及次数（hi/lo 的 10% 缓冲带内）
    touch_top = int((c > hi * 0.90).sum())
    touch_bot = int((c < lo * 1.10).sum())

    # 流动性：近 60 日均成交额（千元 → 亿）
    amt60 = float(np.nanmean(amt[-60:]) / 1e5) if not np.isnan(amt[-60:]).all() else np.nan

    # 近端 120 日：年化斜率 / 最大回撤
    w120 = c[-120:] if n >= 120 else c
    s120 = _annualized_log_slope(np.log(w120))
    dd4 = float((w120 / np.maximum.accumulate(w120) - 1).min() * 100)

    # 单边下跌占比
    negr = _negr(y, 120, -15.0)

    # 低点重心比
    low_center = _swing_low_center(c)

    # 箱内位置 0~100
    close = float(c[-1])
    position = (close - lo) / (hi - lo) * 100.0 if hi > lo else np.nan

    return {
        "box_slope": round(slope, 2),
        "box_r2": round(r2, 4),
        "box_ratio": round(ratio, 2),
        "box_vol": round(vol, 2),
        "box_mdd": round(mdd, 2),
        "box_above250": round(above250, 2) if not np.isnan(above250) else None,
        "box_lift": round(lift, 3),
        "box_touch_top": touch_top,
        "box_touch_bot": touch_bot,
        "box_amt60": round(amt60, 2) if not np.isnan(amt60) else None,
        "box_s120": round(s120, 2),
        "box_dd4": round(dd4, 2),
        "box_negr": round(negr, 2),
        "box_low_center": round(low_center, 3) if not np.isnan(low_center) else None,
        "box_position": round(position, 2) if not np.isnan(position) else None,
    }
