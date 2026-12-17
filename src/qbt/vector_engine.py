"""Backtest vectorized cho nhiều mã: nhanh, không có stop và không size theo rủi ro."""
import pandas as pd


def positions(entry: pd.DataFrame, exit_: pd.DataFrame) -> pd.DataFrame:
    """Tín hiệu vào/ra một chiều → vị thế 0/1 quyết định tại close mỗi nến (ra thắng vào)."""
    target = pd.DataFrame(float("nan"), index=entry.index, columns=entry.columns)
    target = target.mask(entry, 1.0).mask(exit_, 0.0)
    return target.ffill().fillna(0)


def backtest(target: pd.DataFrame, ret: pd.DataFrame, cost=0.0):
    """target: tỷ trọng vốn từng mã, quyết định tại close nến t → ăn lợi suất nến t+1.
    ret: lợi suất mỗi nến. cost: phí mỗi chiều theo tỷ lệ giá trị giao dịch (số, hoặc Series theo mã).
    Trả (held, bt): tỷ trọng đang giữ trong mỗi nến, và kết quả gộp cả danh mục."""
    held = target.shift(1).fillna(0)
    turnover = held.diff().abs().fillna(0)          # đảo chiều +1 → −1 = 2 lần phí
    fee = turnover * cost                           # Series theo mã tự khớp vào từng cột
    strat_ret = (held * ret.fillna(0) - fee).sum(axis=1)
    bt = pd.DataFrame({"turnover": turnover.sum(axis=1), "fee": fee.sum(axis=1),
                       "strat_ret": strat_ret, "equity": (1 + strat_ret).cumprod()})
    return held, bt


def count_trades(held: pd.DataFrame) -> pd.Series:
    """Số lệnh từng mã = số lần chuyển sang một vị thế khác 0."""
    return ((held != held.shift(1, fill_value=0)) & (held != 0)).sum()
