import numpy as np
import pandas as pd
import pytest

from qbt import data, event_engine, indicators, vector_engine
from qbt.instruments import Instrument


def test_backtest_by_hand():
    target = pd.DataFrame({"A": [1, 1, -1, 0], "B": [0, 0.5, 0.5, 0.5]})
    ret = pd.DataFrame({"A": [0.10, 0.02, -0.01, 0.03], "B": [0.0, 0.01, 0.04, -0.02]})
    held, bt = vector_engine.backtest(target, ret, cost=pd.Series({"A": 0.001, "B": 0.002}))
    assert held["A"].tolist() == [0, 1, 1, -1]                       # trễ 1 nến
    assert bt["fee"].tolist() == pytest.approx([0, 0.001, 0.5 * 0.002, 2 * 0.001])   # đảo chiều = 2 lần
    assert bt["strat_ret"].tolist() == pytest.approx([0, 0.02 - 0.001, -0.01 + 0.02 - 0.001, -0.03 - 0.01 - 0.002])
    assert vector_engine.count_trades(held).to_dict() == {"A": 2, "B": 1}


def test_same_trades_and_pnl_as_event_engine(market):
    """Rule không stop, khối lượng cố định, không phí: hai engine ra cùng số lệnh và cùng lãi."""
    df = market["EURUSD"]
    df = df.assign(**{f"{c}_ask": df[f"{c}_bid"] for c in data.OHLC})       # spread = 0
    close = data.bid(df)
    fast, slow = indicators.sma(close, 50), indicators.sma(close, 200)
    table = pd.DataFrame({"entry_long": fast > slow, "entry_short": False, "exit_long": fast < slow,
                          "exit_short": False, "stop_dist": np.nan, "size": 1.0})
    event = event_engine.run({"EURUSD": df}, {"sma": {"EURUSD": table}}, {"EURUSD": Instrument("EUR")})

    target = vector_engine.positions(table[["entry_long"]].set_axis(["EURUSD"], axis=1),
                                     table[["exit_long"]].set_axis(["EURUSD"], axis=1))
    held, _ = vector_engine.backtest(target, close[["close"]].pct_change().set_axis(["EURUSD"], axis=1))
    assert vector_engine.count_trades(held)["EURUSD"] == len(event.trades) > 20

    # vector tính trên chênh lệch open → open thì ra đúng lãi của engine theo sự kiện
    next_open = df["open_bid"].shift(-1).fillna(df["close_bid"])            # nến cuối đóng ở close
    pnl = (held["EURUSD"] * (next_open - df["open_bid"])).sum()
    assert event.trades["pnl"].sum() == pytest.approx(pnl)
