"""Giá khớp và các khoản phí. side: +1 = mua, -1 = bán."""


def fill_price(side, bid, ask, slippage=0.0):
    """Mua ở ask, bán ở bid, slippage luôn bất lợi."""
    return ask + slippage if side == 1 else bid - slippage


def stop_fill_price(direction, stop, open_bid, open_ask, slippage=0.0):
    """Giá khớp khi dính stop. Open đã vượt stop (gap) thì khớp ở open."""
    if direction == 1:                              # đóng long = bán
        return min(open_bid, stop) - slippage
    return max(open_ask, stop) + slippage           # đóng short = mua


def commission_usd(inst, units):
    """Phí MỘT chiều."""
    return units * inst.commission


def swap_usd(inst, direction, units, nights, price):
    """Dương = được nhận. nights: số đêm bị tính (thứ Tư = 3)."""
    rate = inst.swap_long if direction == 1 else inst.swap_short
    return units * rate * nights * inst.to_usd(price)
