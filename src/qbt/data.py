"""Nạp, ghép nhiều mã theo thời gian, và sinh dữ liệu giả."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CLEAN_DIR = ROOT / "data" / "clean"
NY = "America/New_York"

OHLC = ["open", "high", "low", "close"]
PRICE_COLUMNS = [f"{c}_{side}" for side in ("bid", "ask") for c in OHLC]


# ---------------------------------------------------------------- nạp
def add_rollover(df):
    """Thêm cột rollover: số đêm bị tính swap ở đầu nến mở 17h NY; thứ Tư ×3 (quy ước FX)."""
    ny = df.index.tz_convert(NY)
    return df.assign(rollover=np.where(ny.hour == 17, np.where(ny.day_of_week == 2, 3, 1), 0))


def load_symbol(symbol, clean_dir=CLEAN_DIR):
    """Bảng bid + ask H1 của 1 mã, kèm cột rollover."""
    sides = [pd.read_parquet(Path(clean_dir) / f"{symbol}_{side}_H1.parquet").add_suffix(f"_{side}")
             for side in ("bid", "ask")]
    return add_rollover(sides[0].join(sides[1], how="inner"))


def load(symbols, clean_dir=CLEAN_DIR):
    return {s: load_symbol(s, clean_dir) for s in symbols}


def bid(df):
    """Cột bid với tên open/high/low/close: đầu vào của indicators và strategies."""
    return df[[f"{c}_bid" for c in OHLC]].set_axis(OHLC, axis=1)


# ---------------------------------------------------------------- ghép
def align(data):
    """Trải mọi mã lên hợp các index. Trả (index chung, {mã: bảng}, {mã: mảng bool có nến thật}).
    Giờ thiếu nến để NaN, KHÔNG điền giá: engine tự giữ giá gần nhất khi định giá."""
    index = None
    for symbol, df in data.items():
        if not (df.index.is_unique and df.index.is_monotonic_increasing):
            raise ValueError(f"{symbol}: index trùng hoặc không tăng dần")
        index = df.index if index is None else index.union(df.index)
    frames, has_bar = {}, {}
    for symbol, df in data.items():
        frame = df if "rollover" in df else df.assign(rollover=0)
        frames[symbol] = frame.reindex(index)
        has_bar[symbol] = index.isin(df.index)
    return index, frames, has_bar


# ---------------------------------------------------------------- dữ liệu giả
def fake_market(symbols=("EURUSD", "GBPUSD", "USDJPY"), start="2015-01-01", end="2021-01-01",
                vol=0.001, missing=0.002, seed=42):
    """Giá đi ngẫu nhiên (không có lợi thế nào để tìm), tuần FX thật, thiếu vài nến, spread 1 pip.
    Các mã dùng chung một phần biến động nên có tương quan."""
    rng = np.random.default_rng(seed)
    index = pd.date_range(start, end, freq="h", tz="UTC", inclusive="left")
    ny = index.tz_convert(NY)
    closed = ((ny.day_of_week == 4) & (ny.hour >= 17)) | (ny.day_of_week == 5) | \
        ((ny.day_of_week == 6) & (ny.hour < 17))
    index = index[~closed]
    n = len(index)
    common = rng.normal(0, vol, n)

    data = {}
    for symbol in symbols:
        first, pip = (110.0, 0.01) if symbol.endswith("JPY") else (1.2, 0.0001)
        move = 0.6 * common + 0.8 * rng.normal(0, vol, n)       # 0.6² + 0.8² = 1 → vol giữ nguyên
        close = np.cumsum(move)                                  # theo log
        open_ = np.r_[0, close[:-1]]
        # high/low đúng phân phối của bước đi ngẫu nhiên khi đã biết open và close (cầu Brown).
        # Râu vẽ tùy ý làm giá khớp ở stop bị lệch: MR ra −0.015R gộp mỗi lệnh (t = −2.4) thay vì 0
        reach = np.sqrt(move ** 2 - 2 * vol ** 2 * np.log(1 - rng.random((2, n))))
        high, low = (open_ + close + reach[0]) / 2, (open_ + close - reach[1]) / 2
        prices = first * np.exp(pd.DataFrame({"open": open_, "high": high, "low": low, "close": close}, index=index))
        df = (prices - pip / 2).add_suffix("_bid").join((prices + pip / 2).add_suffix("_ask"))
        data[symbol] = add_rollover(df[rng.random(n) >= missing])
    return data
