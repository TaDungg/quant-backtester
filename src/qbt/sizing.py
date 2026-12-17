import math


def round_lots(lots, step=0.01):
    """Làm tròn XUỐNG theo bước lot. Ra 0 = không đủ vốn cho lot nhỏ nhất → bỏ lệnh."""
    return round(math.floor(lots / step + 1e-9) * step, 8)   # 1e-9: tránh 0.15 thành 0.1499999


def risk_usd(inst, lots, entry, stop):
    """Số USD mất nếu chạm stop (chưa tính phí, trượt giá), đổi tiền ở giá stop."""
    return lots * inst.contract * abs(entry - stop) * inst.to_usd(stop)


def notional_usd(inst, lots, price):
    """Giá trị vị thế quy ra USD (để tính đòn bẩy)."""
    return lots * inst.contract * price * inst.to_usd(price)


def stop_position(inst, risk_money, entry, stop, max_notional=math.inf):
    """Số lot để chạm stop thì mất đúng risk_money, có trần giá trị vị thế."""
    lots = risk_money / risk_usd(inst, 1, entry, stop)
    lots = min(lots, max_notional / notional_usd(inst, 1, entry))
    return max(round_lots(lots, inst.lot_step), 0.0)
