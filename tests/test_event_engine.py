"""Các ca tính tay cho engine theo sự kiện (docs/design.md mục 3–5)."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from helpers import bars, signals
from qbt import data, event_engine
from qbt.instruments import INSTRUMENTS, Instrument
from qbt.strategies.mean_reversion import mean_reversion

# mã đơn giản: 1 lot = 1 đơn vị, không phí → lãi = số lot × chênh giá
X = {"X": Instrument("X", lot_step=1), "Y": Instrument("Y", lot_step=1)}
FLAT = (100, 100, 100, 100)


def run_one(df, table, instruments=X, **kw):
    return event_engine.run({"X": df}, {"s": {"X": table}}, instruments, **kw)


# ---------------------------------------------------------------- M2: 2 mã, 6 nến
def test_two_symbols_six_bars_by_hand():
    """EURUSD long đủ 6 nến; USDJPY short, thiếu nến 2, dính stop nến 4. Rủi ro 1%, 10 000 USD."""
    eur = bars([(1.1000, 1.1010, 1.0990, 1.1000),
                (1.1000, 1.1020, 1.0990, 1.1010),
                (1.1010, 1.1030, 1.1000, 1.1020),
                (1.1020, 1.1040, 1.1010, 1.1030),
                (1.1040, 1.1050, 1.1030, 1.1040),
                (1.1040, 1.1050, 1.1030, 1.1040)], spread=0.0002)
    jpy = bars([(100.00, 100.10, 99.90, 100.00),
                (100.00, 100.10, 99.90, 100.00),
                FLAT,                                        # giờ này không có nến
                (99.50, 99.60, 99.20, 99.30),
                (99.30, 100.60, 99.20, 100.40),
                (100.40, 100.50, 100.30, 100.40)], spread=0.02, missing=[2])
    instruments = {s: replace(INSTRUMENTS[s], commission=0.00002) for s in ("EURUSD", "USDJPY")}
    result = event_engine.run(
        {"EURUSD": eur, "USDJPY": jpy},
        {"s": {"EURUSD": signals(eur, stop_dist=0.0050, entry_long=[0], exit_long=[3]),
               "USDJPY": signals(jpy, stop_dist=1.0, entry_short=[1])}},
        instruments, risk_pct=0.01, max_total_risk=0.05)

    # EURUSD: 100 USD / (0.0050 × 100 000) = 0.20 lot = 20 000 EUR, phí 0.4 USD mỗi chiều
    #   vào ask nến 1 = 1.1002, ra bid nến 4 = 1.1040 → +76 USD
    # USDJPY: tín hiệu nến 1, equity 10 015.6 → rủi ro 100.156 USD; 1 lot mất 100 000 / 101 = 990.1 USD
    #   → 0.1011 → 0.10 lot = 10 000 USD, phí 0.2 USD mỗi chiều
    #   nến 2 thiếu → khớp ở open nến 3 = 99.50, stop 100.50; nến 4 high ask 100.62 → dính stop
    #   (99.50 − 100.50) × 10 000 / 100.50 = −99.5025 USD
    assert result.equity.to_numpy() == pytest.approx([
        10_000,
        10_000 - 0.4 + (1.1010 - 1.1002) * 20_000,                                        # 10 015.6
        10_000 - 0.4 + (1.1020 - 1.1002) * 20_000,                                        # 10 035.6
        10_000 - 0.6 + (1.1030 - 1.1002) * 20_000 + (99.50 - 99.32) * 10_000 / 99.32,     # 10 073.5
        10_000 + 76 - 0.8 - 10_000 / 100.50 - 0.4,                                        # 9 975.3
        10_000 + 76 - 0.8 - 10_000 / 100.50 - 0.4])

    t = result.trades.set_index("symbol")
    assert t["lots"].to_dict() == pytest.approx({"EURUSD": 0.20, "USDJPY": 0.10})
    assert t.loc["USDJPY", "entry_time"] == eur.index[3]
    assert t["reason"].to_dict() == {"EURUSD": "exit", "USDJPY": "stop"}
    assert t.loc["EURUSD", "R"] == pytest.approx((76 - 0.8) / 100)


# ---------------------------------------------------------------- kế toán
def test_accounting_identity(market, mr_signals):
    """Equity cuối = vốn + lãi lỗ giá + swap − commission, tính lại từ giá vào/ra của từng lệnh."""
    instruments = {s: replace(i, slippage=0.1 * (0.01 if s == "USDJPY" else 0.0001),
                              swap_long=-0.5 * (0.01 if s == "USDJPY" else 0.0001))
                   for s, i in INSTRUMENTS.items()}
    result = event_engine.run(market, {"MR": mr_signals}, instruments)
    t = result.trades
    assert len(t) > 50 and (t["swap"] != 0).any()

    units = t["lots"] * 100_000
    fx = np.where(t["symbol"] == "USDJPY", 1 / t["exit"], 1.0)
    price_pnl = (units * t["dir"] * (t["exit"] - t["entry"]) * fx).sum()
    commission = (units * 2 * 2.5 / 100_000).sum()
    assert result.equity.iloc[-1] == pytest.approx(10_000 + price_pnl + t["swap"].sum() - commission)
    parts = t[["gross_R", "spread_R", "slip_R", "comm_R", "swap_R"]].sum(axis=1)
    assert parts.to_numpy() == pytest.approx(t["R"].to_numpy())


def test_flat_price_no_costs_no_profit():
    df = bars([FLAT] * 10)
    result = run_one(df, signals(df, stop_dist=1, entry_long=[0, 5], exit_long=[3, 8]))
    assert len(result.trades) == 2
    assert (result.equity == 10_000).all()


# ---------------------------------------------------------------- stop
@pytest.mark.parametrize("direction, bar, expected", [
    ("long", (100, 101, 97, 99), 98),         # chạm trong nến → khớp ở stop
    ("long", (95, 96, 94, 95), 95),           # gap qua stop → khớp ở open
    ("short", (100, 103, 99, 101), 102),
    ("short", (105, 106, 104, 105), 105),
])
def test_stop(direction, bar, expected):
    df = bars([FLAT, FLAT, bar, FLAT])        # tín hiệu nến 0, vào open nến 1 ở 100, stop cách 2
    result = run_one(df, signals(df, stop_dist=2, **{f"entry_{direction}": [0]}))
    trade = result.trades.iloc[0]
    assert (trade["reason"], trade["exit"], trade["exit_time"]) == ("stop", expected, df.index[2])


def test_stop_on_entry_bar():
    df = bars([FLAT, (100, 100, 97, 99), FLAT])
    trade = run_one(df, signals(df, stop_dist=2, entry_long=[0])).trades.iloc[0]
    assert (trade["reason"], trade["exit"], trade["bars"]) == ("stop", 98, 0)
    assert trade["entry_time"] == trade["exit_time"] == df.index[1]
    assert trade["R"] == pytest.approx(-1)


def test_short_stop_uses_ask():
    # high bid 101.9 chưa tới stop 102, high ask 102.1 thì tới
    df = bars([FLAT, FLAT, (100, 101.9, 100, 100), FLAT], spread=0.2)
    trade = run_one(df, signals(df, stop_dist=2, entry_short=[0])).trades.iloc[0]
    assert trade["reason"] == "stop" and trade["exit"] == pytest.approx(102)


def test_slippage_always_hurts():
    inst = {"X": Instrument("X", lot_step=1, slippage=0.5)}
    df = bars([FLAT] * 4)
    for side in ("long", "short"):
        t = run_one(df, signals(df, stop_dist=2, **{f"entry_{side}": [0], f"exit_{side}": [1]}), inst).trades
        assert t["price_pnl"].iloc[0] == pytest.approx(-1.0 * t["lots"].iloc[0])      # 0.5 vào + 0.5 ra


# ---------------------------------------------------------------- vòng đời lệnh
def test_signal_fills_next_open_not_same_bar():
    df = bars([(100, 100, 100, 100), (101, 103, 101, 103), (104, 105, 104, 105), (106, 106, 106, 106)])
    t = run_one(df, signals(df, stop_dist=5, entry_long=[0], exit_long=[2])).trades.iloc[0]
    assert (t["entry"], t["exit"]) == (101, 106)


def test_max_bars_counts_entry_bar_as_one():
    df = bars([FLAT] * 20)
    t = run_one(df, signals(df, stop_dist=1, max_bars=12, entry_long=[0])).trades.iloc[0]
    # vào open nến 1 → nến 1…12 = 12 nến → ra open nến 13
    assert (t["reason"], t["bars"], t["exit_time"]) == ("max_hold", 12, df.index[13])


def test_no_entry_on_exit_bar():
    df = bars([FLAT] * 8)
    t = run_one(df, signals(df, stop_dist=1, entry_long=[0, 3], exit_long=[3])).trades
    assert len(t) == 1


def test_one_position_per_symbol_first_strategy_wins():
    df = bars([FLAT] * 8)
    result = event_engine.run(
        {"X": df}, {"a": {"X": signals(df, stop_dist=1, entry_long=[0], exit_long=[5])},
                    "b": {"X": signals(df, stop_dist=1, entry_short=[0, 2], exit_long=[3])}}, X)
    # b không mở thêm được, và tín hiệu ra của b không đóng được lệnh của a
    assert result.trades["strategy"].tolist() == ["a"]
    assert result.trades["exit_time"].iloc[0] == df.index[6]


def test_open_position_closed_at_end():
    df = bars([FLAT, FLAT, (100, 104, 100, 104)], spread=0.5)
    result = run_one(df, signals(df, stop_dist=5, entry_long=[0]))
    t = result.trades.iloc[0]
    assert (t["reason"], t["exit"]) == ("end", 104)                  # long thoát ở bid
    assert result.equity.iloc[-1] == pytest.approx(10_000 + t["pnl"])


# ---------------------------------------------------------------- swap
def test_swap_once_per_rollover_and_not_on_entry_bar():
    inst = {"X": Instrument("X", lot_step=1, swap_long=-0.1)}
    df = bars([FLAT] * 6)
    df["rollover"] = [0, 1, 0, 3, 0, 0]
    t = run_one(df, signals(df, size=10, entry_long=[0], exit_long=[4]), inst).trades.iloc[0]
    # vào đúng nến 1 (rollover) → không tính đêm đó; nến 3 tính 3 đêm
    assert t["swap"] == pytest.approx(-0.1 * 10 * 3)
    assert np.isnan(t["R"])                                          # không có stop


# ---------------------------------------------------------------- thiếu nến, nhiều mã
def test_missing_bars_wait_for_real_bar():
    x = bars([FLAT, FLAT, FLAT, FLAT, (90, 90, 90, 90), FLAT], missing=[1, 2, 3])
    y = bars([FLAT, (100, 101, 100, 101), (102, 102, 102, 102), FLAT, FLAT, FLAT])
    result = event_engine.run({"X": x, "Y": y}, {"s": {
        "X": signals(x, stop_dist=5, entry_long=[0]),
        "Y": signals(y, stop_dist=5, entry_long=[0], exit_long=[1])}}, X)
    t = result.trades.set_index("symbol")
    assert (t.loc["X", "entry_time"], t.loc["X", "entry"]) == (y.index[4], 90)
    assert (t.loc["Y", "entry_time"], t.loc["Y", "exit"]) == (y.index[1], 102)      # Y vẫn chạy


def test_extra_symbol_without_signals_changes_nothing(market, mr_signals):
    one = event_engine.run({"EURUSD": market["EURUSD"]}, {"MR": {"EURUSD": mr_signals["EURUSD"]}})
    two = event_engine.run({s: market[s] for s in ("EURUSD", "USDJPY")}, {"MR": {"EURUSD": mr_signals["EURUSD"]}})
    pd.testing.assert_frame_equal(one.trades, two.trades)
    pd.testing.assert_series_equal(one.equity, two.equity.loc[one.equity.index])


# ---------------------------------------------------------------- trần rủi ro, đòn bẩy
def test_risk_cap_skips_in_data_order():
    df = bars([FLAT] * 5)
    table = signals(df, stop_dist=1, entry_long=[0])
    result = event_engine.run({"Y": df, "X": df}, {"s": {"X": table, "Y": table}}, X,
                              risk_pct=0.005, max_total_risk=0.008)
    assert result.trades["symbol"].tolist() == ["Y"]                # Y đứng trước trong data
    assert result.skipped[["symbol", "reason"]].values.tolist() == [["X", "trần rủi ro"]]


def test_total_risk_never_exceeds_cap(market, mr_signals):
    cap = 0.0075                                                    # chỉ đủ 1 lệnh 0.5%
    loose = event_engine.run(market, {"MR": mr_signals}, max_total_risk=1).trades
    result = event_engine.run(market, {"MR": mr_signals}, max_total_risk=cap)
    t = result.trades

    def max_risk(t):
        together = [t[(t["entry_time"] <= r.entry_time) & (t["exit_time"] > r.entry_time)]["risk"].sum()
                    / r.equity_at_signal for r in t.itertuples()]
        return max(together)

    assert max_risk(loose) > cap                                    # không có trần thì có vượt
    assert max_risk(t) <= cap * 1.001                               # 0.1%: tỷ giá JPY đổi từ close tới open
    assert (result.skipped["reason"] == "trần rủi ro").any()


def test_leverage_cap_is_for_whole_account():
    df = bars([FLAT] * 4)
    table = signals(df, stop_dist=0.01, entry_long=[0])             # stop quá gần → đụng trần đòn bẩy
    t = event_engine.run({"X": df, "Y": df}, {"s": {"X": table, "Y": table}}, X, max_leverage=2).trades
    assert (t["lots"] * 100).sum() <= 2 * 10_000


# ---------------------------------------------------------------- look-ahead, lỗi đầu vào
def test_engine_past_does_not_depend_on_future(market, mr_signals):
    full = event_engine.run(market, {"MR": mr_signals})
    end = market["EURUSD"].index[8000]
    cut = event_engine.run({s: df.loc[:end] for s, df in market.items()},
                           {"MR": {s: df.loc[:end] for s, df in mr_signals.items()}})
    n = len(cut.equity) - 1                                         # nến cuối bị ép đóng lệnh
    pd.testing.assert_series_equal(cut.equity.iloc[:n], full.equity.iloc[:n])


def test_wrong_signal_index_is_rejected():
    df = bars([FLAT] * 5)
    with pytest.raises(ValueError, match="khác index"):
        run_one(df, signals(df, stop_dist=1).iloc[1:])


def test_cross_pair_is_rejected():
    with pytest.raises(ValueError, match="cặp chéo"):
        Instrument("EUR", "JPY")


# ---------------------------------------------------------------- không tự sinh ra lãi
def test_no_edge_on_random_walk():
    """Giá ngẫu nhiên, gộp nhiều đường giá: lãi trước phí phải bằng 0 trong phạm vi sai số.
    Engine nhìn trước tương lai hay khớp giá quá đẹp thì test này hỏng."""
    trades = []
    for seed in range(5):
        market = data.fake_market(start="2018-01-01", seed=seed)
        tables = {s: mean_reversion(data.bid(df), rsi_n=7) for s, df in market.items()}
        trades.append(event_engine.run(market, {"MR": tables}).trades)
    gross = pd.concat(trades)["gross_R"]
    assert len(gross) > 1500
    assert abs(gross.mean()) < 3 * gross.std() / np.sqrt(len(gross))
