"""Một tài khoản USD chung: tiền, vị thế, sổ lệnh đã đóng.

equity = cash + lãi lỗ đang mở. cash đổi khi đóng lệnh, trừ commission, trả/nhận swap.
"""
import math
from dataclasses import dataclass

from qbt import costs, sizing


@dataclass
class Position:
    strategy: str
    symbol: str
    dir: int                  # +1 long, -1 short
    lots: float
    units: float              # lots × contract
    entry: float
    stop: float               # NaN = không có stop
    entry_time: object
    max_bars: float           # inf = không giới hạn
    equity_at_signal: float   # equity dùng để tính size
    risk: float               # USD mất nếu chạm stop; 0 = không có stop
    spread_in: float
    commission: float
    swap: float = 0.0
    held: int = 0             # số nến thật đã giữ trọn


class Portfolio:
    def __init__(self, instruments, capital):
        self.instruments = instruments
        self.cash = capital
        self.positions = {}       # mã → Position, mỗi mã tối đa 1 vị thế
        self.trades = []

    def open(self, strategy, symbol, direction, lots, price, stop_dist, time,
             spread=0.0, max_bars=math.inf, equity_at_signal=math.nan):
        inst = self.instruments[symbol]
        stop = price - direction * stop_dist          # long: dưới, short: trên
        units = lots * inst.contract
        commission = costs.commission_usd(inst, units)
        self.cash -= commission
        self.positions[symbol] = Position(
            strategy, symbol, direction, lots, units, price, stop, time, max_bars, equity_at_signal,
            risk=0.0 if math.isnan(stop) else sizing.risk_usd(inst, lots, price, stop),
            spread_in=spread, commission=commission)

    def add_swap(self, symbol, usd):
        self.cash += usd
        self.positions[symbol].swap += usd

    def close(self, symbol, price, time, reason, spread=0.0):
        p = self.positions.pop(symbol)
        inst = self.instruments[symbol]
        fx = inst.to_usd(price)
        commission = costs.commission_usd(inst, p.units)
        price_pnl = p.units * p.dir * (price - p.entry) * fx      # đã gồm spread và slippage
        self.cash += price_pnl - commission

        p.commission += commission
        pnl = price_pnl + p.swap - p.commission
        # so với khớp ở giá giữa, không trượt giá
        spread_cost = p.units * (p.spread_in + spread) / 2 * fx
        slip_cost = p.units * 2 * inst.slippage * fx
        risk = p.risk or math.nan                                  # không có stop → R = NaN
        self.trades.append({
            "strategy": p.strategy, "symbol": symbol,
            "entry_time": p.entry_time, "exit_time": time,
            "dir": p.dir, "lots": p.lots, "entry": p.entry, "stop": p.stop, "exit": price,
            "reason": reason, "bars": p.held,
            "price_pnl": price_pnl, "commission": p.commission, "swap": p.swap, "pnl": pnl,
            "equity_at_signal": p.equity_at_signal, "risk": p.risk,
            # ròng = gross + 4 khoản phí
            "gross_R": (price_pnl + spread_cost + slip_cost) / risk,
            "spread_R": -spread_cost / risk,
            "slip_R": -slip_cost / risk,
            "comm_R": -p.commission / risk,
            "swap_R": p.swap / risk,
            "R": pnl / risk,
            "ret": pnl / p.equity_at_signal,
        })

    def open_pnl(self, symbol, price):
        p = self.positions[symbol]
        return p.units * p.dir * (price - p.entry) * self.instruments[symbol].to_usd(price)

    def equity(self, marks):
        """marks: mã → giá thoát được lúc này (long: bid, short: ask)."""
        return self.cash + sum(self.open_pnl(s, marks[s]) for s in self.positions)

    def notional(self, marks):
        return sum(sizing.notional_usd(self.instruments[s], p.lots, marks[s])
                   for s, p in self.positions.items())

    def open_risk(self):
        return sum(p.risk for p in self.positions.values())
