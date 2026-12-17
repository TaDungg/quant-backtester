import numpy as np
import pandas as pd

from qbt.indicators import atr, bollinger, donchian, ema, macd, rsi, sma


def test_sma():
    # Chuỗi close: [10, 20, 30, 40], periods = 3
    # - Index 0, 1: NaN
    # - Index 2: (10 + 20 + 30) / 3 = 20.0
    # - Index 3: (20 + 30 + 40) / 3 = 30.0
    df_sma = pd.DataFrame({"close": [10.0, 20.0, 30.0, 40.0]})
    res_sma = sma(df_sma, periods=3)
    expected_sma = pd.Series([np.nan, np.nan, 20.0, 30.0], name="close")
    pd.testing.assert_series_equal(res_sma, expected_sma)


def test_ema():
    # Chuỗi close: [10, 16, 13], periods = 3 -> alpha = 2 / (3 + 1) = 0.5
    # - Index 0: 10.0
    # - Index 1: 0.5 * 16 + 0.5 * 10 = 13.0
    # - Index 2: 0.5 * 13 + 0.5 * 13 = 13.0
    df_ema = pd.DataFrame({"close": [10.0, 16.0, 13.0]})
    res_ema = ema(df_ema, periods=3)
    expected_ema = pd.Series([10.0, 13.0, 13.0], name="close")
    pd.testing.assert_series_equal(res_ema, expected_ema)


def test_rsi():
    # Chuỗi close: [10, 12, 11, 13], periods = 2 -> alpha = 0.5, min_periods = 2
    # - Index 0, 1: NaN
    # - Index 2: avg_gain = 1.0, avg_loss = 0.5 -> RS = 2.0 -> RSI = 200/3
    # - Index 3: avg_gain = 1.5, avg_loss = 0.25 -> RS = 6.0 -> RSI = 600/7
    df_rsi = pd.DataFrame({"close": [10.0, 12.0, 11.0, 13.0]})
    res_rsi = rsi(df_rsi, periods=2)
    expected_rsi = pd.Series([np.nan, np.nan, 200.0 / 3.0, 600.0 / 7.0])
    pd.testing.assert_series_equal(res_rsi, expected_rsi)


def test_atr():
    # Dữ liệu: TR = [2.0, 4.0, 5.0], periods = 2 -> alpha = 0.5, min_periods = 2
    # - Index 0: NaN
    # - Index 1: 0.5 * 4.0 + 0.5 * 2.0 = 3.0
    # - Index 2: 0.5 * 5.0 + 0.5 * 3.0 = 4.0
    df_atr = pd.DataFrame({
        "high":  [12.0, 15.0, 14.0],
        "low":   [10.0, 11.0, 9.0],
        "close": [11.0, 14.0, 10.0]
    })
    res_atr = atr(df_atr, periods=2)
    expected_atr = pd.Series([np.nan, 3.0, 4.0])
    pd.testing.assert_series_equal(res_atr, expected_atr)


def test_donchian():
    # Dữ liệu: periods = 2, có shift(1)
    # - Index 0, 1: NaN
    # - Index 2: upper = max(10, 15) = 15.0; lower = min(5, 8) = 5.0
    # - Index 3: upper = max(15, 12) = 15.0; lower = min(8, 6) = 6.0
    df_don = pd.DataFrame({
        "high": [10.0, 15.0, 12.0, 18.0],
        "low":  [5.0,  8.0,  6.0,  9.0]
    })
    res_don = donchian(df_don, periods=2)
    expected_don = pd.DataFrame({
        "upper": [np.nan, np.nan, 15.0, 15.0],
        "lower": [np.nan, np.nan, 5.0,  6.0]
    })
    pd.testing.assert_frame_equal(res_don, expected_don)


def test_bollinger():
    # Chuỗi close: [10, 12, 14, 16], periods = 2, num_std = 2.0, ddof = 0
    # - Index 0: NaN
    # - Index 1: mid = 11.0, std = 1.0 -> upper = 13.0, lower = 9.0
    # - Index 2: mid = 13.0, std = 1.0 -> upper = 15.0, lower = 11.0
    # - Index 3: mid = 15.0, std = 1.0 -> upper = 17.0, lower = 13.0
    df_bb = pd.DataFrame({"close": [10.0, 12.0, 14.0, 16.0]})
    res_bb = bollinger(df_bb, periods=2, num_std=2.0)
    expected_bb = pd.DataFrame({
        "upper": [np.nan, 13.0, 15.0, 17.0],
        "mid":   [np.nan, 11.0, 13.0, 15.0],
        "lower": [np.nan, 9.0,  11.0, 13.0]
    })
    pd.testing.assert_frame_equal(res_bb, expected_bb)


def test_macd():
    # Chuỗi close: [10, 13, 16], fast = 2, slow = 3, signal = 2
    # - macd:      [0.0, 0.5, 11/12]
    # - signal:    [0.0, 1/3, 13/18]
    # - histogram: [0.0, 1/6, 7/36]
    df_macd = pd.DataFrame({"close": [10.0, 13.0, 16.0]})
    res_macd = macd(df_macd, fast_periods=2, slow_periods=3, signal_periods=2)
    expected_macd = pd.DataFrame({
        "macd":      [0.0, 0.5,       11.0 / 12.0],
        "signal":    [0.0, 1.0 / 3.0, 13.0 / 18.0],
        "histogram": [0.0, 1.0 / 6.0, 7.0 / 36.0]
    })
    pd.testing.assert_frame_equal(res_macd, expected_macd)
