"""Đối chiếu với engine của algo-ml: chạy một mã thì phải ra cùng từng lệnh.

Các test dùng dữ liệu thật trong data/ (ngoài git); không có thì bỏ qua.
"""
from dataclasses import replace

import pandas as pd
import pytest

from qbt import data, event_engine, indicators
from qbt.instruments import INSTRUMENTS
from qbt.strategies.mean_reversion import mean_reversion
from qbt.strategies.trend import trend
from reference.algo_ml_engine import Backtester

EXPECTED = data.CLEAN_DIR.parent / "reference" / "mr_v3_eurusd_trades.csv"
needs_data = pytest.mark.skipif(not EXPECTED.exists(), reason="không có dữ liệu thật")
COLUMNS = ["dir", "entry", "exit", "gross_R", "spread_R", "comm_R", "swap_R", "R"]


def run_both(symbol, df, table, instrument):
    new = event_engine.run({symbol: df}, {"s": {symbol: table}}, {symbol: instrument})
    max_bars = int(table["max_bars"].iloc[0]) if "max_bars" in table else None
    old = Backtester(df.assign(atr=indicators.atr(data.bid(df), 14)), table["entry_long"], table["entry_short"],
                     table["exit_long"], table["exit_short"], stop_factor=2, max_bars=max_bars, symbol=symbol,
                     commission=2 * instrument.commission,                  # bản cũ: phí khứ hồi
                     swap_long=instrument.swap_long, swap_short=instrument.swap_short)
    old.run()
    return new, old


def assert_same_trades(new, old):
    for c in ("entry_time", "exit_time", "reason"):
        assert list(new[c]) == list(old[c]), c
    for c in new.columns.intersection(COLUMNS):
        assert new[c].to_numpy() == pytest.approx(old[c].to_numpy(), abs=1e-9), c


@needs_data
def test_mr_v3_eurusd_448_trades():
    df = data.load_symbol("EURUSD")
    table = mean_reversion(data.bid(df), rsi_n=10, stop_k=2, max_bars=12)
    result = event_engine.run({"EURUSD": df}, {"MR": {"EURUSD": table}})
    expected = pd.read_csv(EXPECTED, parse_dates=["entry_time", "exit_time"])
    assert len(result.trades) == 448
    assert_same_trades(result.trades, expected)
    assert list(result.trades["lots"]) == list(expected["lots"])
    assert result.equity.iloc[-1] == pytest.approx(10321.659993393081)      # equity cuối của algo-ml


@needs_data
@pytest.mark.parametrize("symbol", INSTRUMENTS)
def test_mr_v3_every_symbol(symbol):
    df = data.load_symbol(symbol)
    table = mean_reversion(data.bid(df), rsi_n=10, stop_k=2, max_bars=12)
    new, old = run_both(symbol, df, table, INSTRUMENTS[symbol])
    assert_same_trades(new.trades, pd.DataFrame(old.trades))


@pytest.mark.parametrize("strategy", [mean_reversion, trend])
def test_fake_data_with_swap(market, strategy):
    """Chạy được khi không có dữ liệu thật. Khác bản cũ đúng một chỗ (design.md mục 4): lệnh giữ qua 17h
    rồi thoát ở open nến 17h vẫn bị tính đêm đó, bản cũ bỏ sót."""
    df = market["EURUSD"]
    inst = replace(INSTRUMENTS["EURUSD"], swap_long=-0.00006, swap_short=-0.00002)
    new, old = run_both("EURUSD", df, strategy(data.bid(df)), inst)
    new, old = new.trades, pd.DataFrame(old.trades)

    exit_at_rollover = (df.loc[new["exit_time"], "rollover"].to_numpy() > 0) & (new["reason"] != "stop").to_numpy()
    assert exit_at_rollover.any()
    assert (new["swap_R"] < old["swap_R"] - 1e-9).tolist() == exit_at_rollover.tolist()
    new["R"] -= new["swap_R"]
    old["R"] -= old["swap_R"]
    assert_same_trades(new.drop(columns="swap_R"), old.drop(columns="swap_R"))
