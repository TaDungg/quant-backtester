# Quant Backtester

A Python library (`qbt`) for backtesting trading strategies on hourly FX and index bars. It runs several symbols and several strategies on one shared USD account, with bid and ask prices, trading costs and position sizing.

The goal is an engine whose every number can be explained and tested. It does not claim that the sample strategies make money: they don't.

## Quick start

You need Python 3.12 or newer. You do not need market data: the example generates synthetic prices.

```bash
git clone https://github.com/TaDungg/quant-backtester.git
cd quant-backtester
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"

python examples/run_example.py
```

The example runs two strategies on three symbols, then a walk-forward test and a Monte Carlo simulation. Open `examples/output/report.md` to see the results.

`requirements-lock.txt` lists the exact versions used during development.

## Write your own backtest

Create a file such as `my_backtest.py` in the project folder, paste this in, and run `python my_backtest.py`:

```python
from qbt import data, event_engine, metrics
from qbt.strategies.mean_reversion import mean_reversion
from qbt.strategies.trend import trend

# 1. Prices: {symbol: table of bid and ask bars}
market = data.fake_market()
bids = {symbol: data.bid(bars) for symbol, bars in market.items()}

# 2. Signals: {strategy name: {symbol: table of signals}}
signals = {
    "mean_reversion": {symbol: mean_reversion(bars) for symbol, bars in bids.items()},
    "trend": {symbol: trend(bars) for symbol, bars in bids.items()},
}

# 3. Run everything on one account, starting with 10,000 USD
result = event_engine.run(market, signals)
print(metrics.summary(result.equity, result.trades).T)
```

`fake_market()` returns a random walk, so any profit you see here is luck.

`result` has three parts:

| Field | Contents |
|---|---|
| `result.equity` | Account value at the close of each bar, including open positions |
| `result.trades` | One row per closed trade: prices, size, exit reason, P&L and costs |
| `result.skipped` | Entry signals that were not traded, and why |

### Add a strategy

A strategy is a function that takes bid bars (`open`, `high`, `low`, `close`) and returns a table of signals with the same index. This one trades breakouts of the 48-bar range. Add it to the end of `my_backtest.py`:

```python
import pandas as pd

def breakout(bars, n=48):
    high = bars["high"].rolling(n).max().shift(1)
    low = bars["low"].rolling(n).min().shift(1)
    up, down = bars["close"] > high, bars["close"] < low
    return pd.DataFrame({
        "entry_long": up,
        "entry_short": down,
        "exit_long": down,
        "exit_short": up,
        "stop_dist": (high - low) / 2,     # distance from the fill price to the stop
    })

result = event_engine.run(market, {"breakout": {symbol: breakout(bars) for symbol, bars in bids.items()}})
print(metrics.summary(result.equity, result.trades).T)
```

Two more columns are optional: `size` (a fixed number of lots, instead of sizing from the stop) and `max_bars` (the longest time to hold a trade).

### Use your own data

Put two Parquet files per symbol in `data/clean/`, for example `EURUSD_bid_H1.parquet` and `EURUSD_ask_H1.parquet`. Each needs `open`, `high`, `low` and `close` columns and a UTC time index. Then replace `fake_market()`:

```python
market = data.load(["EURUSD", "USDJPY"])
```

Contract sizes and commissions are set in `src/qbt/instruments.py` for EURUSD, GBPUSD, AUDUSD, NZDUSD, USDJPY, USDCHF, USDCAD, USA500 and USATECH. Check them against your broker, and add an entry there for any other symbol.

## How the engine works

Each bar is processed in this order:

1. Charge swap on positions held from the previous bar.
2. Fill pending orders at the open, exits before entries. Buys fill at the ask and sells at the bid, plus slippage.
3. Check stops against the bar's low (bid) or high (ask). If the open is already past the stop, fill at the open.
4. Value the account at the close.
5. Read signals at the close. They become orders for the next bar, so a signal never trades on its own bar.

Account rules:

- Each trade risks 0.5% of equity, based on the distance to its stop.
- A new trade is skipped if it would push total open risk above 2.25% of equity.
- Total leverage is capped at 20×.
- Each symbol holds at most one position. If two strategies signal together, the one listed first wins.
- A symbol with a missing bar keeps its last price for valuation, and its orders wait for the next real bar.

The risk and leverage limits and the starting capital are arguments of `event_engine.run`. The reasons behind each rule are in [docs/design.md](docs/design.md) (Vietnamese).

## Project layout

| Path | Contents |
|---|---|
| `src/qbt/event_engine.py`, `portfolio.py` | Main engine and the shared account |
| `src/qbt/vector_engine.py` | Faster engine for quick checks, without stops |
| `src/qbt/data.py`, `instruments.py` | Loading prices, synthetic prices, contract details |
| `src/qbt/costs.py`, `sizing.py` | Spread, slippage, commission, swap and position size |
| `src/qbt/indicators.py`, `strategies/` | Indicators and the two sample strategies |
| `src/qbt/metrics.py`, `plots.py` | Performance statistics and the equity chart |
| `src/qbt/walkforward.py`, `montecarlo.py` | Walk-forward testing and block bootstrap |
| `examples/` | The example from Quick start |
| `notebooks/` | Analysis on real broker data, with saved outputs |
| `docs/` | Design decisions and strategy rules (Vietnamese) |
| `tests/` | Test suite |

The broker data behind the notebooks is not included, so you can read them but not rerun them.

## Tests

```bash
python -m pytest
```

The main checks:

- **Worked by hand:** a two-symbol, six-bar scenario matches a manual calculation, including a JPY pair and a missing bar.
- **Accounting:** final equity equals starting capital plus price P&L plus swap minus commission.
- **No look-ahead:** removing future data does not change past signals or past equity.
- **No false edge:** on random prices, average profit before costs is zero within sampling error.
- **Two engines agree:** the event and vectorized engines give the same trades and P&L for a rule without stops.
- **Matches an earlier engine:** trades agree one by one with a previous single-symbol project on 9 real symbols. This check is skipped without the broker data.

## Limitations

- The sample strategies have no demonstrated edge. Mean reversion on 9 symbols from 2012 to 2020 loses 0.05R per trade after costs (t = -3.3), where 1R is the amount risked on the trade.
- Swap rates and slippage are zero by default, so real costs would be higher.
- Every symbol must have USD on one side. Crosses such as EURJPY are rejected.
- Margin calls, liquidation and partial fills are not simulated.
- The risk cap ignores correlation between symbols, and there is no daily loss limit.

Planned: a daily loss limit, cross pairs, and real swap rates from the broker.
