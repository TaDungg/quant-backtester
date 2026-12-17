import numpy as np
import pandas as pd
import pytest

from qbt import montecarlo as mc
from qbt import walkforward as wf


def trades(n, e_r, seed=0):
    """n lệnh cách đều trong 2012–2015, R quanh e_r."""
    entry = pd.date_range("2012-01-02", "2015-12-20", periods=n, tz="UTC")
    r = np.random.default_rng(seed).normal(e_r, 1, n)
    return pd.DataFrame({"entry_time": entry, "exit_time": entry + pd.Timedelta(hours=5), "R": r, "ret": 0.005 * r})


def test_windows():
    w = list(wf.windows("2012-01-01", "2016-01-01", train_years=3, test_months=6))
    assert len(w) == 2
    assert w[1][1] == w[1][2] == pd.Timestamp("2015-07-01", tz="UTC")       # test nối ngay sau train


def test_run_grid_calls_every_combination():
    res = wf.run_grid(lambda a, b: (a, b), {"a": (1, 2), "b": (10, 20, 30)})
    assert len(res) == 6 and res[(2, 30)] == (2, 30)


def test_walk_forward_picks_best_and_uses_only_test_trades():
    res = wf.run_grid(lambda fast, slow: trades(800, 0.5 if (fast, slow) == (2, 20) else -0.2),
                      {"fast": (1, 2), "slow": (10, 20)})
    table, oos, daily, sharpe, eff = wf.walk_forward(res, ("fast", "slow"), start="2012-01-01", end="2016-01-01")
    assert table[["fast", "slow"]].values.tolist() == [[2, 20], [2, 20]]
    assert oos["entry_time"].min() >= pd.Timestamp("2015-01-01", tz="UTC")
    assert table["n_test"].sum() == len(oos)
    assert sharpe > 0


def test_limited_test():
    res = {(1,): trades(100, 1.0), (2,): trades(100, -1.0)}
    table, pct = wf.limited_test(res, ("a",))
    assert pct == 0.5 and list(table["a"]) == [1, 2]


def test_bootstrap_blocks_keep_order():
    draw = mc.bootstrap(np.arange(100), n_paths=50, block=10)
    assert draw.shape == (50, 100)
    assert (np.diff(draw[:, :10], axis=1) == 1).all()                       # trong khối: ngày liền nhau


def test_path_stats():
    stats = mc.path_stats(np.array([[0.1, -0.5, 0.0]]), days_per_year=3)
    assert stats.loc[0, "max_dd"] == pytest.approx(-0.5)
    assert stats.loc[0, "cagr"] == pytest.approx(1.1 * 0.5 - 1)
