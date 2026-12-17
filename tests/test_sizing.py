import pytest

from qbt import sizing
from qbt.instruments import INSTRUMENTS

EURUSD, USDJPY = INSTRUMENTS["EURUSD"], INSTRUMENTS["USDJPY"]


def test_stop_position_eurusd():
    # rủi ro 50 USD; 1 lot lỗ 0.00289 × 100 000 = 289 USD → 0.173 → 0.17 lot
    assert sizing.stop_position(EURUSD, 50, 1.2, 1.2 - 0.00289) == pytest.approx(0.17)


def test_stop_position_usdjpy():
    # 1 lot lỗ 0.5 × 100 000 = 50 000 JPY ÷ 100 (giá stop) = 500 USD → 50 / 500 = 0.10 lot
    assert sizing.stop_position(USDJPY, 50, 100.5, 100.0) == pytest.approx(0.10)


def test_notional_cap():
    # stop 1 pip → 5 lot; trần 200 000 USD ÷ 125 000 USD/lot = 1.6 lot
    assert sizing.stop_position(EURUSD, 50, 1.25, 1.2499, max_notional=200_000) == pytest.approx(1.6)
    assert sizing.stop_position(EURUSD, 50, 1.25, 1.2499, max_notional=-1) == 0      # đã hết hạn mức


def test_too_small_returns_zero():
    # rủi ro 0.5 USD, 1 lot lỗ 1000 USD → 0.0005 lot → làm tròn xuống 0
    assert sizing.stop_position(EURUSD, 0.5, 1.2, 1.19) == 0
