import numpy as np
import pytest

from qbt.strategies.mean_reversion import mean_reversion
from qbt.strategies.trend import trend


def lookahead_bars(signal_fn, df, positions):
    """Các nến t mà tín hiệu tính trên df đầy đủ ≠ tín hiệu tính trên df cắt tới t."""
    full = signal_fn(df)
    bad = []
    for t in positions:
        cut = signal_fn(df.iloc[:t + 1])        # bỏ mọi thứ sau nến t
        if not full.iloc[t].equals(cut.iloc[-1]):
            bad.append(t)
    return bad


def positions_to_check(df, signals, n=30):
    rng = np.random.default_rng(42)
    ny_hour = df.index.tz_convert("America/New_York").hour
    near_16 = np.where(ny_hour == 15)[0][-5:]       # nến 15h NY: nến sau mở lúc 16h → bộ lọc giờ phải chặn
    random_t = rng.integers(600, len(df) - 1, size=n)
    # nến có tín hiệu vào: hiếm, rút ngẫu nhiên dễ trượt hết
    entries = np.where(signals["entry_long"] | signals["entry_short"])[0]
    entries = entries[entries >= 600][:10]
    assert len(entries) > 0
    return [*near_16, *random_t, *entries, len(df) - 2]


@pytest.mark.parametrize("strategy", [mean_reversion, trend])
def test_no_lookahead(strategy, fake_bid):
    positions = positions_to_check(fake_bid, strategy(fake_bid))
    assert lookahead_bars(strategy, fake_bid, positions) == []


@pytest.mark.parametrize("strategy", [mean_reversion, trend])
def test_checker_catches_lookahead(strategy, fake_bid):
    # test của test: tín hiệu nến t dùng kết quả nến t+1 → phải bị bắt
    def cheat(df):
        signals = strategy(df)
        signals["entry_long"] = signals["entry_long"].shift(-1, fill_value=False)
        signals["entry_short"] = signals["entry_short"].shift(-1, fill_value=False)
        return signals

    positions = positions_to_check(fake_bid, cheat(fake_bid))
    assert len(lookahead_bars(cheat, fake_bid, positions)) > 0
