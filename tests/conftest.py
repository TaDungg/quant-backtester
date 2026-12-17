import numpy as np
import pandas as pd
import pytest

from qbt import data
from qbt.strategies.mean_reversion import mean_reversion


@pytest.fixture(scope="session")
def fake_bid():
    """Nến H1 ngẫu nhiên, seed cố định → test chạy được khi không có data/."""
    rng = np.random.default_rng(42)
    n = 6000
    index = pd.date_range("2020-01-01", periods=n, freq="h", tz="UTC")
    close = 1.1 * np.exp(np.cumsum(rng.normal(0, 0.001, n)))
    open_ = np.r_[1.1, close[:-1]]
    wick = np.abs(rng.normal(0, 0.0005, (2, n)))
    return pd.DataFrame({
        "open": open_,
        "high": np.maximum(open_, close) + wick[0],
        "low": np.minimum(open_, close) - wick[1],
        "close": close,
    }, index=index)


@pytest.fixture(scope="session")
def market():
    """3 mã giả có bid/ask, thiếu nến, 2 năm."""
    return data.fake_market(start="2019-01-01")


@pytest.fixture(scope="session")
def mr_signals(market):
    return {s: mean_reversion(data.bid(df), rsi_n=7) for s, df in market.items()}
