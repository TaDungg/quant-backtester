import pandas as pd

from qbt import indicators
from qbt.strategies.filters import can_enter


def trend(df: pd.DataFrame, stop_k: float = 2) -> pd.DataFrame:
    """Rule trend EMA20/50/200 (docs/rules.md mục 2) trên df bid."""
    ema20 = indicators.ema(df, 20)
    ema50 = indicators.ema(df, 50)
    ema200 = indicators.ema(df, 200)
    ok = can_enter(df)

    entry_long = (ema20 > ema50) & (ema50 > ema200) & \
        (df["close"] > ema20) & (ema50 > ema50.shift(5))
    entry_short = (ema20 < ema50) & (ema50 < ema200) & \
        (df["close"] < ema20) & (ema50 < ema50.shift(5))

    return pd.DataFrame({
        "entry_long": entry_long & ok,
        "entry_short": entry_short & ok,
        "exit_long": ema20 < ema50,
        "exit_short": ema20 > ema50,
        "stop_dist": stop_k * indicators.atr(df, 14),
    })
