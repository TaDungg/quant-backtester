import numpy as np
import pandas as pd


def bars(rows, spread=0.0, start="2024-01-02 00:00", missing=()):
    """rows = [(open, high, low, close) giá bid], mỗi dòng 1 giờ. ask = bid + spread.
    missing: thứ tự các giờ không có nến (vẫn phải ghi dòng giữ chỗ trong rows)."""
    index = pd.date_range(start, periods=len(rows), freq="h", tz="UTC")
    b = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=index, dtype=float)
    df = b.add_suffix("_bid").join((b + spread).add_suffix("_ask"))
    return df.drop(index[list(missing)])


def signals(df, stop_dist=np.nan, size=None, max_bars=None, **at):
    """Bảng tín hiệu toàn False, trừ các giờ ghi trong at, vd entry_long=[0], exit_long=[3] (giờ thứ mấy)."""
    hour = ((df.index - df.index[0]) / pd.Timedelta(hours=1)).astype(int)
    out = pd.DataFrame({c: np.isin(hour, at.get(c, []))
                        for c in ("entry_long", "entry_short", "exit_long", "exit_short")}, index=df.index)
    out["stop_dist"] = stop_dist
    if size is not None:
        out["size"] = size
    if max_bars is not None:
        out["max_bars"] = max_bars
    return out
