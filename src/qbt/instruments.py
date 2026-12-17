"""Thông số từng mã: contract size, tiền định giá, phí."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Instrument:
    base: str
    quote: str = "USD"
    contract: float = 1        # 1 lot = bao nhiêu đơn vị công cụ
    lot_step: float = 0.01
    commission: float = 0.0    # USD / 1 đơn vị, MỘT chiều
    slippage: float = 0.0      # đơn vị giá, mỗi lần khớp
    swap_long: float = 0.0     # tiền định giá / 1 đơn vị / 1 đêm (âm = phải trả)
    swap_short: float = 0.0

    def __post_init__(self):
        if "USD" not in (self.base, self.quote):
            raise ValueError(f"{self.base}/{self.quote}: cặp chéo cần thêm giá đồng định giá/USD")

    def to_usd(self, price):
        """Hệ số đổi tiền định giá sang USD, price = giá hiện tại của chính mã này."""
        return 1.0 if self.quote == "USD" else 1 / price


# kiểm lại Specification trên MT5 của broker. Swap tạm = 0 (chưa có số MT5)
FX_COMMISSION = 2.5 / 100_000      # $2.5 / lot / chiều


def _fx(base, quote):
    return Instrument(base, quote, contract=100_000, commission=FX_COMMISSION)


INSTRUMENTS = {
    "EURUSD": _fx("EUR", "USD"),
    "GBPUSD": _fx("GBP", "USD"),
    "AUDUSD": _fx("AUD", "USD"),
    "NZDUSD": _fx("NZD", "USD"),
    "USDJPY": _fx("USD", "JPY"),
    "USDCHF": _fx("USD", "CHF"),
    "USDCAD": _fx("USD", "CAD"),
    "USA500": Instrument("USA500", commission=0.125),      # CFD chỉ số: 1 lot = 1 × chỉ số
    "USATECH": Instrument("USATECH", commission=0.313),
}
