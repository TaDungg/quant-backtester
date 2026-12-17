# Plan: Multi-Asset Quantitative Backtesting Engine

Viết ngày 2026-12-17.

## 1. Mục tiêu

Một engine chạy **nhiều mã, nhiều chiến lược trên một tài khoản chung**, có test chứng minh từng phần tính đúng.

Giá trị nằm ở chỗ giải thích được từng dòng, không phải ở chỗ nhanh hay nhiều tính năng hơn thư viện có sẵn. Engine đúng không có nghĩa là chiến lược có lãi: hai việc này tách riêng trong báo cáo.

**Xong project khi:** clone repo về, cài, chạy một lệnh là ra kết quả ví dụ và toàn bộ test qua.

## 2. Phạm vi

| Làm | Không làm lúc này |
|---|---|
| Nến H1, nhiều mã, một tài khoản USD | Tick, sổ lệnh |
| Engine theo sự kiện và engine vectorized | Giao dịch thật, kết nối MT5 |
| Spread, commission, slippage, swap | Mô phỏng ký quỹ và thanh lý |
| Size theo stop, trần tổng rủi ro | Tối ưu danh mục, forecast, vol targeting |
| Walk-forward, Monte Carlo | Giao diện web, database |

## 3. Đã có gì từ `algo-ml`

| Phần | File cũ | Cần làm |
|---|---|---|
| Vòng lặp, bid/ask, stop, max hold | `backtest_engine.py` (1 mã) | **Tự viết lại** cho nhiều mã |
| Size theo stop | `sizing.py` | Thêm trần tổng rủi ro |
| Vectorized | `backtest.py` | Nhiều cột, có phí |
| Metrics | `metrics.py` | Thêm chuỗi thua dài nhất, ngày tệ nhất |
| Walk-forward, Monte Carlo | `walkforward.py`, `montecarlo.py` | Bỏ lưới RSI/hold/k viết cứng |

Phần lõi (vòng lặp, portfolio) tự viết, rồi dùng bản cũ để đối chiếu kết quả.

## 4. Cấu trúc

```
quant-backtester/
├── README.md                # tiếng Anh
├── pyproject.toml
├── requirements-lock.txt
├── docs/
│   ├── plan.md              # file này
│   ├── design.md            # các quyết định đã chốt
│   └── rules.md, mr_rules.md   # luật của hai chiến lược, chép từ algo-ml
├── data/                    # dữ liệu thật, ngoài git
├── src/qbt/
│   ├── data.py              # nạp, ghép nhiều mã theo thời gian, dữ liệu giả
│   ├── instruments.py       # contract size, tiền định giá, phí từng mã
│   ├── costs.py             # giá khớp, commission, swap
│   ├── sizing.py            # size theo stop
│   ├── portfolio.py         # tiền, vị thế, equity chung
│   ├── event_engine.py      # vòng lặp, trần rủi ro
│   ├── vector_engine.py
│   ├── indicators.py
│   ├── metrics.py
│   ├── plots.py
│   ├── walkforward.py
│   ├── montecarlo.py
│   └── strategies/          # mean_reversion.py, trend.py, filters.py
├── notebooks/               # 01_data → 06_walkforward_montecarlo, dùng dữ liệu thật
├── examples/                # chạy bằng dữ liệu giả, seed cố định
└── tests/
```

`data/` nằm ngoài git nên người clone về không có dữ liệu thật. Vì vậy `examples/` dùng giá **sinh ngẫu nhiên với seed cố định**, vừa chạy được ngay vừa không vướng quyền phân phối dữ liệu của broker.

**Thư viện:** `pandas`, `numpy`, `pyarrow`, `matplotlib`. Nhóm `dev`: `pytest`, `ipykernel`, `vectorbt` (chỉ để đối chiếu ở M3).

## 5. Thiết kế

### 5.1 Giao diện chiến lược

```python
def mean_reversion(df, rsi_n=14):
    # trả bảng cùng index với df:
    # entry_long, entry_short, exit_long, exit_short, stop_dist
    ...
```

Chiến lược chỉ trả tín hiệu. Engine lo khớp lệnh, phí, size và tiền, nên một hàm chạy được ở cả hai engine.

**Nhiều mã:** chiến lược trả `dict`, tên mã → bảng tín hiệu.

Bảng có thể có thêm cột `size`. Có thì engine dùng luôn, không có thì size theo `stop_dist`.

### 5.2 Thứ tự trong một nến

1. Trả hoặc nhận swap cho vị thế **đang giữ từ nến trước**.
2. Khớp lệnh chờ ở giá open, cộng spread và slippage. Lệnh đóng khớp trước, lệnh mở khớp sau.
3. Kiểm stop trong nến. Gap qua stop thì khớp ở open.
4. Tính equity theo close của **mọi** mã đang mở.
5. Đọc tín hiệu tại close, tính size, tạo lệnh chờ cho nến sau.

Swap đứng trước khớp lệnh để vị thế vừa mở đúng giờ rollover không bị tính cho đêm nó chưa giữ.

Lệnh chờ chỉ ngăn việc khớp ngay trong nến ra tín hiệu. Nó **không** ngăn được hàm chiến lược lỡ dùng dữ liệu tương lai, nên vẫn cần test look-ahead ở mục 8.

### 5.3 Thiếu nến

- **Định giá:** dùng close gần nhất đã có.
- **Khớp lệnh:** không bao giờ khớp ở giá điền. Lệnh chờ đợi tới nến thật kế tiếp của mã đó.

## 6. Các mốc

Một buổi khoảng 4 giờ. Tổng ước lượng 11–14 buổi, chỉnh lại sau M1.

### M0. Khởi tạo (nửa buổi)
- [x] `.venv`, `pyproject.toml`, `.gitignore`
- [x] `git init` và commit đầu tiên
- [x] Import được `qbt`, một test đầu tiên chạy qua
- [x] Chốt `docs/design.md` (mục 7)

### M1. Lõi một mã (3 buổi)
Xong 2026-12-18: 448 lệnh khớp từng R, từng lot và equity cuối; cả 9 mã cũng khớp từng lệnh (`tests/test_parity_algo_ml.py`).

Từ khóa: class `Portfolio`, pending order, bid/ask, `to_numpy()` thay vì `iterrows`, `pytest.approx`.

**Xong khi:** MR v3 EURUSD (RSI 10, hold 12, k 2) ra đúng **448 lệnh** như `algo-ml`, R từng lệnh khớp.

Chạy trên đúng đoạn dữ liệu và mức phí đã ra con số 448, slippage bằng 0. Không đụng dữ liệu 2021 trở đi nếu OOS của Mốc 1 chưa mở.

### M2. Nhiều mã (3 buổi)
Xong 2026-12-18: `test_two_symbols_six_bars_by_hand`, `notebooks/03_multi_asset.ipynb`.

Từ khóa: hợp các index thời gian, quy đổi lãi lỗ về USD, open risk, equity chung.

**Xong khi:** kịch bản 2 mã, 6 nến khớp với tính tay, trong đó một mã không định giá bằng USD và một mã thiếu nến.

### M3. Vectorized (2 buổi)
Xong 2026-12-18: cùng 167 lệnh; phần lệch lãi do giá khớp và phí (`notebooks/04_vector_engine.ipynb`).

Từ khóa: `shift(1)`, turnover, phí theo thay đổi vị thế, broadcasting nhiều cột.

**Xong khi:** với một rule không stop, hai engine ra cùng số lệnh và giải thích được phần lệch lãi. Đối chiếu thêm với `vectorbt`.

### M4. Chiến lược và metrics (2 buổi)
- [x] `mean_reversion`, `trend`
- [x] Đủ metrics ở mục 9

**Xong khi:** mọi metrics khớp ví dụ tính tay, và hai chiến lược qua test look-ahead.

### M5. Kiểm định và README (2–3 buổi)
Từ khóa: `itertools.product`, truyền hàm làm tham số, block bootstrap.

- [x] Walk-forward nhận chiến lược và lưới bất kỳ
- [x] Monte Carlo nhận chuỗi R hoặc lợi suất bất kỳ
- [x] README tiếng Anh: cách chạy, giả định khớp lệnh, hạn chế

**Xong khi:** một lệnh chạy ví dụ từ dữ liệu đến báo cáo.

## 7. Cần chốt trong `docs/design.md`

Đã chốt đủ 8 câu ngày 2026-12-18, xem [design.md](design.md).

Chốt xong thì không đổi giữa chừng. Nếu buộc phải đổi, ghi lý do và chạy lại toàn bộ test.

M1 phải chọn giống `algo-ml`, nếu không con số 448 sẽ không khớp.

## 8. Test bắt buộc

- [x] **Kế toán:** equity cuối = vốn đầu + lãi lỗ giá (đã đóng và đang mở) + swap − commission
- [x] **Look-ahead:** tín hiệu ở nến t không đổi khi cắt bỏ dữ liệu sau t
- [x] **Giá đi ngang, phí bằng 0:** lãi bằng 0
- [x] **Stop:** chạm trong nến; gap qua stop; chạm ngay nến vào lệnh; cả chiều long và short
- [x] **Thiếu nến một mã:** mã kia vẫn chạy, không khớp ở giá điền
- [x] **Swap:** mở đúng giờ rollover thì không tính; đang giữ thì tính đúng một lần
- [x] **Trần rủi ro:** tổng rủi ro lúc mở lệnh không bao giờ vượt trần
- [x] **Một mã là trường hợp riêng:** thêm mã thứ hai không có tín hiệu nào thì kết quả không đổi

Spread và slippage đã nằm trong giá khớp, nên đừng trừ thêm lần nữa ở test kế toán.

## 9. Metrics

| Chỉ số | Định nghĩa | Hay sai |
|---|---|---|
| CAGR | (equity cuối ÷ đầu)^(1/năm) − 1 | Đếm nến thay vì năm thật |
| Sharpe | TB ÷ std lợi suất ngày × √(số ngày mỗi năm) | FX ~252–260 ngày, phải ghi rõ lịch đang dùng |
| Sortino | Như Sharpe, chỉ lấy độ lệch phía lỗ | Chia cho số ngày lỗ thay vì mọi ngày |
| MDD | Mức giảm lớn nhất từ đỉnh equity | Bỏ qua lỗ thả nổi |
| Ngày tệ nhất | Lỗ lớn nhất trong một ngày | Quên so với giới hạn prop: 5% ngày, 10% tổng |
| Calmar | CAGR ÷ \|MDD\| | So hai hệ khác độ dài dữ liệu |
| Expectancy | R trung bình mỗi lệnh | Không kèm số lệnh và t |
| Chuỗi thua | Số lệnh lỗ liên tiếp dài nhất | Quên rằng càng nhiều lệnh thì chuỗi càng dài |

## 10. Rủi ro của project

| Rủi ro | Cách xử lý |
|---|---|
| Viết mãi không xong vì thêm tính năng | Mọi ý tưởng mới ghi vào mục "Later" của README, không làm trước M5 |
| Không khớp 448 lệnh | So lệnh đầu tiên bị lệch, không so tổng. Kiểm RSI, bid/ask, đếm max hold |
| Vòng lặp quá chậm khi walk-forward | Tính tín hiệu một lần cho mỗi tham số, lặp trên mảng numpy |
| Bản cũ cũng sai | Con số 448 chỉ chứng minh hai bản giống nhau. Ví dụ tính tay mới chứng minh đúng |
| MR v3 chưa qua limited-test | Chỉ dùng làm chiến lược mẫu, không nhận là có lãi |
