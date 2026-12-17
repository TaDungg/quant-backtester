import numpy as np
import pandas as pd

WARMUP = 600      # 3 × 200 nến đầu: chờ EMA200 ổn định


def can_enter(df: pd.DataFrame, warmup: int = WARMUP) -> np.ndarray:
    # không vào lệnh nếu nến khớp (t+1) mở lúc 16–17h NY (spread rộng, rollover)
    # giờ nến t+1 lấy từ LỊCH (index + 1h), không dùng shift(-1): ở nến cuối, shift(-1) ra NaN
    next_hour = (df.index + pd.Timedelta(hours=1)
                 ).tz_convert("America/New_York").hour
    return ~np.isin(next_hour, [16, 17]) & (np.arange(len(df)) >= warmup)
