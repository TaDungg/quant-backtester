import numpy as np
import pandas as pd
import pytest

from qbt import metrics
from qbt.metrics import avg_hold, expectancy, profit_factor, win_rate


def test_trade_metrics():
    trades = pd.DataFrame({"ret": [0.02, -0.01, 0.00, 0.03, -0.02],
                           "bars": [4, 2, 1, 6, 2]})
    assert win_rate(trades) == pytest.approx(
        0.4)   # hòa vốn không tính là thắng
    assert profit_factor(trades) == pytest.approx(0.05 / 0.03)
    assert expectancy(trades) == pytest.approx(0.004)
    assert avg_hold(trades) == pytest.approx(3.0)


def test_losing_streak():
    assert metrics.longest_losing_streak([1, -1, -1, 0, -1, -1, -1, 2]) == 3      # hòa vốn cắt chuỗi
    assert metrics.longest_losing_streak([1, 2]) == 0


def test_expectancy_r():
    e_r, t = metrics.expectancy_r(pd.DataFrame({"R": [1.0, -1.0, 2.0, np.nan]}))
    assert e_r == pytest.approx(2 / 3)
    assert t == pytest.approx((2 / 3) / (np.std([1, -1, 2], ddof=1) / np.sqrt(3)))


def test_trading_day_starts_17h_new_york():
    # mùa đông: 17h NY = 22h UTC. 2024-01-05 là thứ Sáu
    index = pd.DatetimeIndex(["2024-01-04 21:00", "2024-01-04 22:00", "2024-01-07 22:00"], tz="UTC")
    assert list(metrics.trading_day(index)) == list(
        pd.DatetimeIndex(["2024-01-04", "2024-01-05", "2024-01-08"]))


@pytest.fixture
def equity():
    # 3 ngày giao dịch, mỗi ngày 2 nến: cuối ngày 100 → 110 → 99
    index = pd.DatetimeIndex(["2024-01-02 10:00", "2024-01-02 20:00", "2024-01-03 10:00",
                              "2024-01-03 20:00", "2024-01-04 10:00", "2024-01-04 20:00"], tz="UTC")
    return pd.Series([100.0, 100, 105, 110, 88, 99], index=index)


def test_daily_metrics(equity):
    assert metrics.daily_returns(equity).tolist() == pytest.approx([0, 0.10, -0.10])
    assert metrics.worst_day(equity) == pytest.approx(88 / 110 - 1)               # đáy trong ngày, không phải cuối ngày
    assert metrics.max_drawdown_equity(equity) == pytest.approx(88 / 110 - 1)     # có lỗ thả nổi


def test_sharpe_sortino_cagr():
    r = pd.Series([0.01, -0.02, 0.03, 0.0], index=pd.date_range("2024-01-01", periods=4, freq="122D"))
    years = 366 / 365.25
    scale = np.sqrt(4 / years)
    assert metrics.sharpe(r) == pytest.approx(0.005 / np.std(r, ddof=1) * scale)
    assert metrics.sortino(r) == pytest.approx(0.005 / np.sqrt(0.02 ** 2 / 4) * scale)     # chia cho mọi ngày
    assert metrics.cagr(r) == pytest.approx((1.01 * 0.98 * 1.03) ** (1 / years) - 1)


def test_summary_columns(equity):
    trades = pd.DataFrame({"ret": [0.1, -0.1], "bars": [1, 2], "R": [1.0, -1.0]})
    row = metrics.summary(equity, trades).iloc[0]
    assert row["losing_streak"] == 1 and row["n_trades"] == 2 and row["e_r"] == 0
    assert row["calmar"] == pytest.approx(row["cagr"] / abs(row["max_dd"]))
