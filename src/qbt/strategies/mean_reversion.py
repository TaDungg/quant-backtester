import pandas as pd

from qbt import indicators
from qbt.strategies.filters import can_enter


def mean_reversion(df: pd.DataFrame, rsi_n: int = 14, stop_k: float = 2,
                   max_bars: int = 12) -> pd.DataFrame:
    """MR v3 (docs/mr_rules.md) trên df bid."""
    rsi = indicators.rsi(df, rsi_n)
    ema200 = indicators.ema(df, 200)
    ok = can_enter(df)

    entry_long = (df["close"] > ema200) & (
        ema200 > ema200.shift(24)) & (rsi.shift(1) <= 30) & (rsi > 30)
    entry_short = (df["close"] < ema200) & (
        ema200 < ema200.shift(24)) & (rsi.shift(1) >= 70) & (rsi < 70)

    return pd.DataFrame({
        "entry_long": entry_long & ok,
        "entry_short": entry_short & ok,
        "exit_long": rsi >= 55,
        "exit_short": rsi <= 45,
        "stop_dist": stop_k * indicators.atr(df, 14),
        "max_bars": max_bars,
    })
