"""End-to-end example on synthetic prices: data -> signals -> engine -> metrics -> walk-forward -> Monte Carlo.

    python examples/run_example.py

Writes examples/output/report.md and two figures. Prices are a seeded random walk, so there is no edge
to find. A single path can still look good or bad by luck, so step 2 repeats the run on other seeds.
"""
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from qbt import data, event_engine, metrics, plots
from qbt import montecarlo as mc
from qbt import walkforward as wf
from qbt.strategies.mean_reversion import mean_reversion
from qbt.strategies.trend import trend

OUT = Path(__file__).resolve().parent / "output"
SEEDS = range(10)
START, END = "2015-01-01", "2021-01-01"
GRID = {"rsi_n": (7, 10), "max_bars": (6, 12), "stop_k": (2, 3)}


def table(df, digits=3):
    """DataFrame -> Markdown table."""
    df = df.round(digits)
    rows = [list(df.columns), ["---"] * len(df.columns), *df.astype(str).values.tolist()]
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in rows)


def run_both(market):
    """Two strategies, three symbols, one account."""
    bids = {s: data.bid(df) for s, df in market.items()}
    return event_engine.run(market, {
        "mean_reversion": {s: mean_reversion(b, rsi_n=7) for s, b in bids.items()},
        "trend": {s: trend(b) for s, b in bids.items()},
    })


def main():
    started = time.time()
    OUT.mkdir(exist_ok=True)
    market = data.fake_market(start=START, end=END)
    bids = {s: data.bid(df) for s, df in market.items()}

    # 1. one price path
    result = run_both(market)
    trades = result.trades
    plots.plot_equity(result.equity.pct_change(), "Synthetic data: 2 strategies, 3 symbols, 1 account",
                      OUT / "equity.png")
    summary = metrics.summary(result.equity, trades).T.reset_index().set_axis(["metric", "value"], axis=1)
    costs = trades.groupby("strategy")[["gross_R", "spread_R", "slip_R", "comm_R", "swap_R", "R"]].mean()
    costs.insert(0, "trades", trades.groupby("strategy").size())

    # 2. the same run on other random paths: is the result above luck?
    paths = []
    for seed in SEEDS:
        t = run_both(data.fake_market(start=START, end=END, seed=seed)).trades
        paths.append({"seed": seed, "trades": len(t), "gross_R": t["gross_R"].mean(), "R": t["R"].mean()})
    paths = pd.DataFrame(paths)

    # 3. walk-forward: any strategy, any grid
    def run(**params):
        signals = {s: mean_reversion(b, **params) for s, b in bids.items()}
        return event_engine.run(market, {"mean_reversion": signals}).trades

    res = wf.run_grid(run, GRID)
    windows, oos, oos_daily, sharpe_oos, efficiency = wf.walk_forward(
        res, tuple(GRID), min_trades=30, start=START, end=END, train_years=2)

    # 4. Monte Carlo on the stitched out-of-sample daily returns
    draws = mc.bootstrap(oos_daily, n_paths=2000, block=20)
    mc_stats = mc.mc_summary(mc.path_stats(draws)).reset_index().set_axis(["metric", "value"], axis=1)
    band = mc.equity_band(draws)
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.fill_between(band.index, band["p5"], band["p95"], alpha=0.2, label="5th to 95th percentile")
    ax.plot(band.index, band["p50"], label="Median")
    ax.plot(band.index, (1 + oos_daily).cumprod().to_numpy(), color="black", label="Walk-forward")
    ax.set(xlabel="Days since start", ylabel="Equity (start = 1)", title="Block bootstrap, 20-day blocks")
    ax.legend()
    fig.savefig(OUT / "monte_carlo.png", dpi=150, bbox_inches="tight")

    e_r, t_stat = metrics.expectancy_r(oos)
    (OUT / "report.md").write_text(f"""# Example report (synthetic data)

Prices are a random walk: there is no edge to find. Whatever one path shows below is luck.

## Portfolio

![Equity](equity.png)

{table(summary)}

### Average R per trade, by source

{table(costs.reset_index())}

Entry signals skipped: {result.skipped["reason"].value_counts().to_dict() or "none"}

## The same run on {len(paths)} other price paths

{table(paths)}

Average over paths: gross {paths["gross_R"].mean():+.3f} R per trade (standard error {paths["gross_R"].sem():.3f}), net {paths["R"].mean():+.3f} R. Gross should be zero within about two standard errors; net is lower by the costs.

## Walk-forward (mean reversion, {len(res)} parameter sets)

{table(windows)}

Out of sample: {len(oos)} trades, {e_r:+.3f} R per trade (t = {t_stat:+.2f}), Sharpe {sharpe_oos:+.2f}, walk-forward efficiency {efficiency:.2f} (nan when the average train Sharpe is not positive).

## Monte Carlo

![Monte Carlo](monte_carlo.png)

{table(mc_stats, 2)}
""", encoding="utf-8")
    print(f"{len(trades)} trades, final equity {result.equity.iloc[-1]:,.2f} USD")
    print(f"Report: {OUT / 'report.md'} ({time.time() - started:.0f} s)")


if __name__ == "__main__":
    main()
