# Quant Backtester

An event-driven backtesting engine that runs several symbols and several strategies on one shared USD account, plus a small vectorized engine for quick checks. Hourly FX and index bars, with bid and ask prices.

The goal is an engine whose every number can be explained and tested. It is not a claim that the sample strategies make money: they don't.

## Run it

Python 3.12 or newer. No market data needed: the example uses synthetic prices with a fixed seed.

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"

python examples/run_example.py    # writes examples/output/report.md
python -m pytest
```

`requirements-lock.txt` lists the exact versions used during development.

## Use it

```python
from qbt import data, event_engine, metrics
from qbt.strategies.mean_reversion import mean_reversion
from qbt.strategies.trend import trend

market = data.fake_market()                               # {symbol: bid/ask bars}, random walk: any profit is luck
bids = {s: data.bid(df) for s, df in market.items()}

result = event_engine.run(market, {
    "mean_reversion": {s: mean_reversion(b) for s, b in bids.items()},
    "trend": {s: trend(b) for s, b in bids.items()},
})
print(metrics.summary(result.equity, result.trades).T)
```

A strategy is a function that takes bars and returns a table of signals: `entry_long`, `entry_short`, `exit_long`, `exit_short`, `stop_dist`, and optionally `size` (lots) and `max_bars`. The engine handles fills, costs, sizing and cash.

| Module | What it does |
|---|---|
| `event_engine`, `portfolio` | Bar loop, pending orders, stops, shared account |
| `vector_engine` | Fast multi-column backtest without stops |
| `instruments`, `costs`, `sizing` | Contract sizes, spread, commission, slippage, swap, size from stop distance |
| `metrics` | CAGR, Sharpe, Sortino, drawdown, worst day, expectancy with t-stat |
| `walkforward`, `montecarlo` | Any strategy and parameter grid; block bootstrap on any return series |

## Fill assumptions

Within each bar, in this order:

1. Swap on positions held from the previous bar.
2. Pending orders fill at the open: buys at ask, sells at bid, plus slippage. Exits before entries.
3. Stops are checked against the bar's low (bid) or high (ask). If the open is already past the stop, the fill is at the open.
4. Equity is marked at the close, including open positions.
5. Signals are read at the close and become pending orders for the next bar.

A symbol with a missing bar keeps its last price for valuation and never fills at a made-up price. Each trade risks 0.5% of equity. New trades are skipped once total open risk would exceed 2.25%. All decisions are in [docs/design.md](docs/design.md) (Vietnamese).

## How it is tested

- A two-symbol, six-bar scenario worked out by hand, with a non-USD quote currency and a missing bar.
- Accounting identity: final equity equals starting capital plus price P&L plus swap minus commission.
- Stops: touched, gapped, and hit on the entry bar, long and short.
- No look-ahead: cutting off future data does not change past signals or past equity.
- On random-walk prices, average profit before costs is zero within sampling error.
- The vectorized and event engines produce the same trades and P&L for a rule without stops.
- Trade by trade agreement with the single-symbol engine of an earlier project on 9 real symbols (skipped when `data/` is absent).

## Limitations

- No margin calls, liquidation or partial fills.
- Every symbol must have USD on one side. Crosses such as EURJPY are rejected.
- The risk cap ignores correlation and limits risk at one moment, not losses over a day.
- Swap rates are set to zero until real broker values are filled in.
- The sample strategies have no demonstrated edge. Mean reversion on 9 symbols, 2012 to 2020, loses 0.05R per trade after costs (t = -3.3).

The notebooks in `notebooks/` use broker data that is not distributed with this repository. Their saved outputs can be read without it.

## Later

- Daily loss limit that stops new entries.
- Cross pairs, using a second price for currency conversion.
- Real swap rates from the broker.
