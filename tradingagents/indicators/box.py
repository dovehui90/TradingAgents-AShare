"""箱体震荡指标：480 交易日滚动窗口的箱体振幅 / 效率比 / 箱内位置。

用于选股神器「箱体震荡股池」策略，纯滚动计算、无未来函数：
- box_amplitude：箱体振幅%（(max_high - min_low) / min_low）
- box_efficiency：Kaufman 效率比 |close - close_(-w)| / Σ|日涨跌|，0=纯震荡、1=纯趋势
- box_position：当前价在箱体内的位置 0~100（0=箱底，100=箱顶）
"""
import pandas as pd

BOX_WINDOW = 480  # 2 年（约 480 交易日）


def compute_box_metrics(df: pd.DataFrame, window: int = BOX_WINDOW) -> pd.DataFrame:
    """按 (high/low/close) 算滚动箱体指标，返回与原 df 等长的 DataFrame。

    前 window-1 根 K 线窗口不足，三列均为 NaN（调用方自行 dropna 或判空）。
    """
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)

    roll_max = high.rolling(window, min_periods=window).max()
    roll_min = low.rolling(window, min_periods=window).min()
    rng = roll_max - roll_min

    amplitude = (rng / roll_min) * 100.0
    position = (close - roll_min) / rng * 100.0

    path = close.diff().abs().rolling(window, min_periods=window).sum()
    efficiency = (close - close.shift(window)).abs() / path

    return pd.DataFrame({
        "box_amplitude": amplitude.round(2),
        "box_efficiency": efficiency.round(4),
        "box_position": position.round(2),
    })
