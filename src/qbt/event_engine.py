"""Engine theo sự kiện: nhiều mã, nhiều chiến lược, một tài khoản. Quy tắc: docs/design.md.

    result = run(data, signals)

data:    {mã: bảng giá bid/ask}
signals: {tên chiến lược: {mã: bảng tín hiệu}}
"""
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from qbt import costs, sizing
from qbt.data import PRICE_COLUMNS, align
from qbt.instruments import INSTRUMENTS
from qbt.portfolio import Portfolio

SIGNAL_COLUMNS = ["entry_long", "entry_short", "exit_long", "exit_short", "stop_dist"]


@dataclass
class Result:
    equity: pd.Series          # tại close mỗi nến, gồm lãi lỗ đang mở
    trades: pd.DataFrame       # mỗi lệnh đã đóng = 1 dòng
    skipped: pd.DataFrame      # tín hiệu vào bị bỏ và lý do


@dataclass
class Entry:                   # lệnh mở chờ khớp
    strategy: str
    dir: int
    lots: float
    stop_dist: float
    max_bars: float
    equity: float              # equity lúc có tín hiệu
    risk: float                # rủi ro ước tính, giữ chỗ trong trần
    notional: float


def _to_lists(table, columns):
    # list Python đọc từng phần tử nhanh hơn .iloc và mảng numpy
    return {c: table[c].tolist() for c in columns}


def _prepare_signals(data, signals, index):
    """→ {mã: [(tên chiến lược, {cột: list})]} trên trục thời gian chung."""
    out = {symbol: [] for symbol in data}
    for name, tables in signals.items():
        for symbol, table in tables.items():
            if not table.index.equals(data[symbol].index):
                raise ValueError(f"{name}/{symbol}: bảng tín hiệu khác index với bảng giá")
            t = table.reindex(index)
            for c in SIGNAL_COLUMNS[:4]:
                t[c] = t[c].eq(True)                         # giờ thiếu nến → False
            t["size"] = t["size"] if "size" in table else np.nan
            t["max_bars"] = t["max_bars"].fillna(np.inf) if "max_bars" in table else np.inf
            out[symbol].append((name, _to_lists(t, SIGNAL_COLUMNS + ["size", "max_bars"])))
    return out


def run(data, signals, instruments=INSTRUMENTS, capital=10_000, risk_pct=0.005,
        max_total_risk=0.0225, max_leverage=20):
    index, frames, has_bar = align(data)
    bars = {s: _to_lists(f, PRICE_COLUMNS + ["rollover"]) for s, f in frames.items()}
    has_bar = {s: h.tolist() for s, h in has_bar.items()}
    strategies = _prepare_signals(data, signals, index)
    # nến nào có tín hiệu vào, của bất kỳ chiến lược nào: để bỏ qua nhanh các nến còn lại
    any_entry = {s: np.any([cols[c] for _, cols in strategies[s] for c in ("entry_long", "entry_short")],
                           axis=0).tolist() if strategies[s] else [False] * len(index)
                 for s in data}

    pf = Portfolio(instruments, capital)
    entries, exits = {}, {}     # lệnh chờ: mã → Entry, mã → lý do đóng
    marks = {}                  # mã đang giữ → giá thoát được gần nhất
    equity_curve, skipped = [], []

    def spread(symbol, t, at="open"):
        return bars[symbol][f"{at}_ask"][t] - bars[symbol][f"{at}_bid"][t]

    def close_position(symbol, t, price, reason, at="open"):
        pf.close(symbol, price, index[t], reason, spread(symbol, t, at))
        exits.pop(symbol, None)

    def make_entry(symbol, name, cols, t, equity):
        """Tính size tại close nến t. Trả Entry, hoặc chuỗi lý do bỏ lệnh."""
        direction = 1 if cols["entry_long"][t] else -1
        b, inst = bars[symbol], instruments[symbol]
        stop_dist, lots = cols["stop_dist"][t], cols["size"][t]
        price = b["close_ask"][t] if direction == 1 else b["close_bid"][t]   # giá khớp ước tính
        fixed_size = not math.isnan(lots)
        if not fixed_size:
            if not stop_dist > 0:                            # NaN hoặc 0
                return "không có stop"
            used = pf.notional(marks) + sum(e.notional for e in entries.values())
            lots = sizing.stop_position(inst, equity * risk_pct, price, price - direction * stop_dist,
                                        max_notional=equity * max_leverage - used)
            if lots == 0:
                return "lot = 0"
        risk = 0.0 if math.isnan(stop_dist) else \
            sizing.risk_usd(inst, lots, price, price - direction * stop_dist)
        if not fixed_size:
            waiting = sum(e.risk for e in entries.values())
            if pf.open_risk() + waiting + risk > equity * max_total_risk:
                return "trần rủi ro"
        return Entry(name, direction, lots, stop_dist, cols["max_bars"][t], equity,
                     risk, sizing.notional_usd(inst, lots, price))

    for t in range(len(index)):
        # (1) swap cho vị thế giữ từ nến trước
        for symbol, p in pf.positions.items():
            b = bars[symbol]
            if has_bar[symbol][t] and b["rollover"][t] > 0:
                pf.add_swap(symbol, costs.swap_usd(instruments[symbol], p.dir, p.units,
                                                   b["rollover"][t], b["open_bid"][t]))

        # (2) khớp lệnh chờ ở open: đóng trước, mở sau. Mã thiếu nến thì chờ tiếp
        for symbol in [s for s in exits if has_bar[s][t]]:
            b = bars[symbol]
            price = costs.fill_price(-pf.positions[symbol].dir, b["open_bid"][t], b["open_ask"][t],
                                     instruments[symbol].slippage)
            close_position(symbol, t, price, exits[symbol])
        for symbol in [s for s in entries if has_bar[s][t]]:
            e, b = entries.pop(symbol), bars[symbol]
            price = costs.fill_price(e.dir, b["open_bid"][t], b["open_ask"][t],
                                     instruments[symbol].slippage)
            pf.open(e.strategy, symbol, e.dir, e.lots, price, e.stop_dist, index[t],
                    spread(symbol, t), e.max_bars, e.equity)

        # (3) stop trong nến, kể cả nến vừa vào. stop = NaN thì phép so sánh luôn False
        for symbol, p in list(pf.positions.items()):
            if not has_bar[symbol][t]:
                continue
            b = bars[symbol]
            hit = b["low_bid"][t] <= p.stop if p.dir == 1 else b["high_ask"][t] >= p.stop
            if hit:
                price = costs.stop_fill_price(p.dir, p.stop, b["open_bid"][t], b["open_ask"][t],
                                              instruments[symbol].slippage)
                close_position(symbol, t, price, "stop")

        # (4) định giá theo close; mã thiếu nến giữ giá gần nhất
        for symbol, p in pf.positions.items():
            if has_bar[symbol][t]:
                marks[symbol] = bars[symbol]["close_bid" if p.dir == 1 else "close_ask"][t]
                p.held += 1
        equity = pf.equity(marks)
        equity_curve.append(equity)

        # (5) tín hiệu tại close → lệnh chờ cho nến sau
        for symbol in data:
            p = pf.positions.get(symbol)
            if not has_bar[symbol][t] or (p is None and not any_entry[symbol][t]):
                continue
            if p is not None:
                cols = dict(strategies[symbol])[p.strategy]      # chỉ chiến lược đã mở mới được đóng
                if cols["exit_long" if p.dir == 1 else "exit_short"][t]:
                    exits[symbol] = "exit"
                elif p.held >= p.max_bars:
                    exits[symbol] = "max_hold"
                continue
            for name, cols in strategies[symbol]:
                if not (cols["entry_long"][t] or cols["entry_short"][t]):
                    continue
                entry = make_entry(symbol, name, cols, t, equity)
                if isinstance(entry, Entry):
                    entries[symbol] = entry
                    break                                        # chiến lược đứng trước được ưu tiên
                skipped.append({"time": index[t], "symbol": symbol, "strategy": name, "reason": entry})

    # hết dữ liệu: đóng ở close cuối cùng của từng mã
    for symbol, p in list(pf.positions.items()):
        last = len(index) - 1 - has_bar[symbol][::-1].index(True)
        b = bars[symbol]
        price = costs.fill_price(-p.dir, b["close_bid"][last], b["close_ask"][last],
                                 instruments[symbol].slippage)
        close_position(symbol, last, price, "end", at="close")
    if equity_curve:
        equity_curve[-1] = pf.cash

    return Result(pd.Series(equity_curve, index=index, name="equity"),
                  pd.DataFrame(pf.trades),
                  pd.DataFrame(skipped, columns=["time", "symbol", "strategy", "reason"]))
