from itertools import product

import numpy as np
import pandas as pd

from qbt import metrics


def windows(start="2012-01-01", end="2021-01-01", train_years=3, test_months=6):
    """Sinh các cửa sổ walk-forward trượt: (train_start, train_end, test_start, test_end).
    Nửa khoảng [start, end): lọc bằng entry_time >= start & entry_time < end."""
    train_start = pd.Timestamp(start, tz="UTC")
    end = pd.Timestamp(end, tz="UTC")
    while True:
        train_end = train_start + pd.DateOffset(years=train_years)
        test_start = train_end                                  # test nối ngay sau train
        test_end = test_start + pd.DateOffset(months=test_months)
        if test_end > end:                                      # cửa sổ test vượt IS → dừng
            break
        yield train_start, train_end, test_start, test_end
        train_start = train_start + pd.DateOffset(months=test_months)   # trượt 6 tháng


def run_grid(run, grid):
    """Chạy run(**tham số) cho mọi tổ hợp của grid = {tên tham số: các giá trị}.
    run trả bảng lệnh (result.trades). Trả {bộ giá trị (tuple): bảng lệnh}."""
    return {values: run(**dict(zip(grid, values))) for values in product(*grid.values())}


def daily_returns(trades, start, end, col="ret"):
    """Lợi suất theo NGÀY của các lệnh VÀO trong [start, end), gộp mọi mã.
    col="R": tổng R theo ngày (dùng cho Monte Carlo chọn % rủi ro).
    Lời/lỗ tính vào ngày đóng lệnh (đã chốt, không mark-to-market); ngày không có lệnh = 0."""
    start = pd.to_datetime(start, utc=True)       # nhận cả chuỗi lẫn Timestamp UTC từ windows()
    end = pd.to_datetime(end, utc=True)
    inside = (trades["entry_time"] >= start) & (trades["entry_time"] < end)
    t = trades[inside]
    daily = t.groupby(t["exit_time"].dt.floor("D"))[col].sum()
    # lịch đủ ngày: từ start tới hết ngày đóng lệnh cuối (lệnh vào sát end có thể đóng sau end)
    last = max(end, daily.index.max() + pd.Timedelta(days=1)) if len(daily) else end
    days = pd.date_range(start, last, freq="D", inclusive="left")
    return daily.reindex(days, fill_value=0.0)


def limited_test(res, names, start="2012-01-01", end="2014-01-01"):
    """Test giới hạn: % tổ hợp có tổng R > 0 (sau phí) trong [start, end).
    Cổng: ≥ 70% đi tiếp · 30–70% vùng lửng · < 30% bỏ."""
    start = pd.to_datetime(start, utc=True)
    end = pd.to_datetime(end, utc=True)
    rows = []
    for key, trades in res.items():
        t = trades[(trades["entry_time"] >= start) & (trades["entry_time"] < end)]
        rows.append({**dict(zip(names, key)), "n": len(t),
                     "sum_R": t["R"].sum(), "e_r": t["R"].mean()})
    table = pd.DataFrame(rows)
    pct = (table["sum_R"] > 0).mean()
    return table, pct


def walk_forward(res, names, min_trades=50, **window_args):
    """Walk-forward trên res = {bộ tham số (tuple): bảng lệnh gộp mọi mã}, names = tên các tham số.
    Mỗi cửa sổ: tổ hợp có >= min_trades lệnh trong train → chọn Sharpe ngày cao nhất →
    lấy lệnh của tổ hợp đó VÀO trong đoạn test. Nối các đoạn test thành chuỗi lệnh OOS.
    Hạn chế: ở ranh giới cửa sổ, lệnh của tham số cũ còn mở có thể chồng lên lệnh của tham số mới."""
    rows = []
    test_trades = []
    test_dates = []                                # (đầu, cuối) mỗi đoạn test → mốc của chuỗi nối liền
    for train_start, train_end, test_start, test_end in windows(**window_args):
        test_dates.append((test_start, test_end))
        # (1) chấm mọi tổ hợp trên train
        best_key, best_sharpe, best_n = None, -np.inf, 0
        for key, trades in res.items():
            n = ((trades["entry_time"] >= train_start) & (trades["entry_time"] < train_end)).sum()
            if n < min_trades:                     # quá ít lệnh → loại
                continue
            s = metrics.sharpe(daily_returns(trades, train_start, train_end))
            if s > best_sharpe:
                best_key, best_sharpe, best_n = key, s, n

        row = {"train_start": train_start.date(), "test_start": test_start.date(),
               **dict.fromkeys(names), "n_train": best_n,
               "sharpe_train": None, "n_test": 0, "sharpe_test": None, "e_r_test": None}
        if best_key is None:                       # không tổ hợp nào đủ lệnh → cửa sổ trống
            rows.append(row)
            continue

        # (2) áp tổ hợp đã chọn sang đoạn test
        trades = res[best_key]
        t = trades[(trades["entry_time"] >= test_start) & (trades["entry_time"] < test_end)].copy()
        for name, value in zip(names, best_key):
            t[name] = value
        test_trades.append(t)
        row.update({**dict(zip(names, best_key)),
                    "sharpe_train": best_sharpe, "n_test": len(t),
                    "sharpe_test": metrics.sharpe(daily_returns(t, test_start, test_end)),
                    "e_r_test": t["R"].mean()})
        rows.append(row)

    table = pd.DataFrame(rows)
    oos = pd.concat(test_trades, ignore_index=True).sort_values("entry_time")
    # (3) chuỗi test nối liền: 1 chuỗi ngày từ đầu đoạn test đầu tới hết đoạn test cuối
    oos_daily = daily_returns(oos, test_dates[0][0], test_dates[-1][1])
    sharpe_oos = metrics.sharpe(oos_daily)
    train_mean = table["sharpe_train"].mean()
    # hiệu suất walk-forward; mẫu số ≤ 0 thì tỷ số vô nghĩa (âm ÷ âm ra số dương 'đẹp') → NaN
    efficiency = sharpe_oos / train_mean if train_mean > 0 else np.nan
    return table, oos, oos_daily, sharpe_oos, efficiency
