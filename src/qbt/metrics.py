import numpy as np
import pandas as pd


def years(strat_ret: pd.Series) -> float:
    return (strat_ret.index[-1] - strat_ret.index[0]).days / 365.25


def per_year(strat_ret: pd.Series) -> float:
    return len(strat_ret) / years(strat_ret)


def cagr(strat_ret: pd.Series) -> float:
    end_equity = (1 + strat_ret).prod()
    return end_equity ** (1 / years(strat_ret)) - 1


def ann_vol(strat_ret: pd.Series) -> float:
    return strat_ret.std() * np.sqrt(per_year(strat_ret))


def sharpe(strat_ret: pd.Series) -> float:
    return strat_ret.mean() / strat_ret.std() * np.sqrt(per_year(strat_ret))


def sortino(strat_ret: pd.Series) -> float:
    downside_dev = np.sqrt((strat_ret.clip(upper=0) ** 2).mean())
    return strat_ret.mean() / downside_dev * np.sqrt(per_year(strat_ret))


def max_drawdown(strat_ret: pd.Series) -> float:
    equity = (1 + strat_ret).cumprod()
    peaks = equity.cummax().clip(lower=1)
    return (equity / peaks - 1).min()


def calmar(strat_ret: pd.Series) -> float:
    return cagr(strat_ret) / abs(max_drawdown(strat_ret))


def skew(strat_ret: pd.Series) -> float:
    return strat_ret.skew()


def n_trades(trades: pd.DataFrame) -> int:
    return len(trades)


def win_rate(trades: pd.DataFrame) -> float:
    # quy ước: hòa vốn (ret = 0) không tính là thắng
    return (trades["ret"] > 0).mean()


def profit_factor(trades: pd.DataFrame) -> float:
    gross_win = trades.loc[trades["ret"] > 0, "ret"].sum()
    gross_loss = trades.loc[trades["ret"] < 0, "ret"].sum()
    return gross_win / abs(gross_loss)   # không có lệnh thua → inf


def expectancy(trades: pd.DataFrame) -> float:
    return trades["ret"].mean()   # lợi suất TB mỗi lệnh


def avg_hold(trades: pd.DataFrame) -> float:
    return trades["bars"].mean()   # số nến giữ TB


def longest_losing_streak(result_profits):
    streaks = []
    current = 0
    for p in result_profits:
        if p < 0:
            current += 1
        else:
            streaks.append(current)
            current = 0
    streaks.append(current)
    return max(streaks)


def expectancy_r(trades: pd.DataFrame) -> tuple[float, float]:
    """(R trung bình mỗi lệnh, t-stat). |t| < 2: chưa phân biệt được với 0."""
    r = trades["R"].dropna()
    return r.mean(), r.mean() / (r.std() / np.sqrt(len(r)))


# ---------------------------------------------------------------- theo ngày giao dịch
def trading_day(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Ngày bắt đầu 17h New York: nến 17h thứ Hai thuộc ngày thứ Ba, tối Chủ nhật thuộc thứ Hai."""
    ny = index.tz_convert("America/New_York").tz_localize(None)
    return (ny + pd.Timedelta(hours=7)).floor("D")


def daily_returns(equity: pd.Series) -> pd.Series:
    """Equity mỗi nến → lợi suất mỗi ngày giao dịch. Chỉ có ngày có nến: FX ≈ 260 ngày/năm."""
    end_of_day = equity.groupby(trading_day(equity.index)).last()
    return end_of_day / end_of_day.shift(1, fill_value=equity.iloc[0]) - 1


def worst_day(equity: pd.Series) -> float:
    """Mức lỗ sâu nhất TRONG một ngày so với equity cuối ngày trước, gồm lỗ thả nổi (tại close nến)."""
    day = equity.groupby(trading_day(equity.index))
    return min((day.min() / day.last().shift(1, fill_value=equity.iloc[0]) - 1).min(), 0.0)


def max_drawdown_equity(equity: pd.Series) -> float:
    return (equity / equity.cummax() - 1).min()


def summary(equity: pd.Series, trades: pd.DataFrame = None, name: str = "strategy") -> pd.DataFrame:
    """Sharpe, Sortino, vol tính trên lợi suất ngày; max DD và ngày tệ nhất tính trên equity mỗi nến."""
    r = daily_returns(equity)
    max_dd = max_drawdown_equity(equity)
    row = {
        "cagr": cagr(r),
        "ann_vol": ann_vol(r),
        "sharpe": sharpe(r),
        "sortino": sortino(r),
        "max_dd": max_dd,
        "worst_day": worst_day(equity),
        "calmar": cagr(r) / abs(max_dd) if max_dd < 0 else np.nan,
    }
    if trades is not None and len(trades):
        e_r, t_stat = expectancy_r(trades)
        row |= {
            "n_trades": n_trades(trades),
            "win_rate": win_rate(trades),
            "profit_factor": profit_factor(trades),
            "e_r": e_r,
            "t_stat": t_stat,
            "avg_hold": avg_hold(trades),
            "losing_streak": longest_losing_streak(trades["ret"]),
        }
    return pd.DataFrame(row, index=[name])
