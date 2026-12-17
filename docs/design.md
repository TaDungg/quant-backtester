# Thiết kế: các quyết định đã chốt

Chốt ngày 2026-12-18. Đổi quyết định nào thì thêm dòng ở mục 7 (ngày, lý do) và chạy lại toàn bộ test.

Nguyên tắc chọn: chạy một mã thì phải ra đúng kết quả của `algo-ml` (448 lệnh MR v3 EURUSD). Chỗ nào `algo-ml` không có câu trả lời vì chỉ chạy một mã, chọn cách đơn giản nhất mà giải thích được.

## 1. Tám câu hỏi của kế hoạch

| Câu hỏi | Quyết định | `algo-ml` |
|---|---|---|
| Size theo equity lúc nào? | Equity chung tại **close nến tín hiệu**, gồm lãi lỗ đang mở của mọi mã | Giống: một mã thì lúc có tín hiệu không có lệnh mở, nên vốn đã chốt = equity |
| Stop đặt từ đâu? | Từ **giá khớp**: `stop = giá khớp ∓ stop_dist`. `stop_dist` lấy tại nến tín hiệu và không dời | Giống |
| Nhiều tín hiệu vượt trần rủi ro? | Xét theo **thứ tự mã trong `data`**. Lệnh làm vượt trần thì **bỏ hẳn**, không giảm size, và ghi vào `result.skipped` | Không có |
| Trần tổng rủi ro? | **2.25% equity** | Không có |
| Một mã giữ hai vị thế? | **Không.** Tối đa 1 vị thế mỗi mã, tính chung mọi chiến lược. Chiến lược đứng trước trong `signals` được ưu tiên | Giống (`rules.md` mục 4) |
| Tín hiệu vào và ra cùng nến? | Đang giữ lệnh: chỉ xét ra, nến đó không vào lệnh mới. Đang không có lệnh: chỉ xét vào. Long và short cùng lúc: lấy long | Giống |
| Quy đổi USD? | Bằng **giá của chính mã đó tại lúc phát sinh**: giá khớp khi đóng lệnh, close khi định giá, open khi trả swap | Giống, trừ swap (bản cũ đổi lúc đóng lệnh) |
| Một ngày bắt đầu lúc nào? | **17h New York** | Bản cũ chia theo 00:00 UTC |

### Lý do

- **Trần 2.25%:** mỗi lệnh rủi ro 0.5%, tức tối đa 4 lệnh cộng một khoảng đệm. Không có đệm thì lệnh thứ tư hay bị loại chỉ vì equity vừa nhích xuống.
- **Bỏ hẳn thay vì giảm size:** mọi lệnh giữ cùng mức rủi ro. Cái giá: mã đứng sau trong danh sách bị bỏ nhiều hơn.
- **17h New York:** trùng mốc tính swap, và nến tối Chủ nhật được gộp vào ngày thứ Hai nên tuần FX có đúng 5 ngày.
- **Size tính tại close:** lúc có tín hiệu chưa biết giá open nến sau. `algo-ml` dùng giá khớp để đổi tiền và tính trần đòn bẩy, nên lot có thể lệch một bước ở mã như USDJPY. R từng lệnh không đổi, vì lãi và rủi ro cùng tỷ lệ với lot.

## 2. Dữ liệu vào và ra

```python
result = event_engine.run(data, signals)
```

- **`data`**: `{mã: bảng}`. Cột bắt buộc: `open/high/low/close` × `_bid/_ask`. Cột tùy chọn: `rollover` (số đêm tính swap ở đầu nến).
- **`signals`**: `{tên chiến lược: {mã: bảng}}`. Bảng phải cùng index với bảng giá của mã.
- **`result`**: `equity`, `trades`, `skipped`.

Cột của bảng tín hiệu:

| Cột | Bắt buộc | Nghĩa |
|---|---|---|
| `entry_long`, `entry_short`, `exit_long`, `exit_short` | Có | bool, tính xong tại close nến |
| `stop_dist` | Có | Khoảng cách stop theo đơn vị giá. NaN = không có stop, khi đó phải có `size` |
| `size` | Không | Số lot. Có thì dùng luôn: không làm tròn, không xét trần rủi ro và đòn bẩy |
| `max_bars` | Không | Giữ tối đa bao nhiêu nến. Nến vào lệnh là nến 1 |

600 nến đầu không vào lệnh. Việc này do chiến lược làm (`strategies/filters.py`), vì số nến khởi động phụ thuộc chỉ báo.

## 3. Thứ tự trong một nến

1. Trả hoặc nhận swap cho vị thế giữ từ nến trước.
2. Khớp lệnh chờ ở open. Lệnh đóng trước, lệnh mở sau.
3. Kiểm stop trong nến, kể cả nến vừa vào. Open đã vượt stop thì khớp ở open.
4. Tính equity theo close: long theo bid, short theo ask.
5. Đọc tín hiệu, tính size, tạo lệnh chờ.

Trong một nến không biết high hay low đến trước. Hệ chỉ có stop, không có take profit, nên điều này không ảnh hưởng kết quả.

## 4. Khớp lệnh và chi phí

| Khoản | Cách tính |
|---|---|
| Spread | Mua ở ask, bán ở bid. Đã nằm trong giá khớp, **không trừ thêm** |
| Slippage | Cố định theo mã (đơn vị giá), luôn bất lợi, áp cho mọi lần khớp kể cả stop. Mặc định 0 |
| Commission | USD mỗi đơn vị, mỗi chiều, trừ lúc khớp |
| Swap | `units × swap × rollover`, theo tiền định giá. Mặc định 0 vì chưa có số MT5 |

`equity = vốn đầu + lãi lỗ giá (đã đóng và đang mở) + swap − commission`

**Khác `algo-ml` một chỗ:** lệnh giữ qua 17h rồi thoát đúng ở open nến 17h vẫn bị tính swap đêm đó. Bản cũ bỏ sót trường hợp này. Swap đang bằng 0 nên các kết quả cũ không đổi.

Đòn bẩy tối đa 20×, tính trên tổng giá trị vị thế của **cả tài khoản**.

`R = lãi ròng ÷ rủi ro lúc khớp`, tách thành `gross_R + spread_R + slip_R + comm_R + swap_R`. Lệnh không có stop thì R = NaN.

## 5. Thiếu nến

- Trục thời gian là hợp index của mọi mã.
- **Định giá:** dùng close gần nhất đã có.
- **Khớp lệnh:** lệnh chờ đợi tới nến thật kế tiếp của mã đó.
- `max_bars` đếm nến thật, không đếm giờ.
- Hết dữ liệu: lệnh còn mở được đóng ở close cuối cùng của mã, lý do `end`.

## 6. Hạn chế đã biết

- Không mô phỏng ký quỹ, thanh lý, khớp một phần.
- Chỉ nhận mã có USD ở một bên. Cặp chéo như EURJPY báo lỗi, vì cần thêm giá USDJPY.
- Trần rủi ro cộng rủi ro từng lệnh, không xét tương quan. Các cặp cùng chân USD có thể lỗ cùng lúc, và gap qua stop làm lỗ lớn hơn 1R.
- Trần chỉ giới hạn rủi ro **cùng lúc**, không giới hạn lỗ trong ngày. Dính stop xong hệ được vào lại ngay: MR v3 trên 9 mã có ngày lỗ 4.1% (2020-05-01, 9 lệnh thua liên tiếp), sát giới hạn 5% của prop firm. Muốn chặn thì cần thêm luật dừng giao dịch trong ngày.
- Lệnh không có stop không được tính vào trần rủi ro.
- Swap rơi đúng vào giờ mã đó thiếu nến thì bị bỏ qua.
- Walk-forward: tham số được chọn trên bảng lệnh chạy sẵn, nên lệnh của bộ cũ có thể chồng lên lệnh của bộ mới ở ranh giới cửa sổ. Lợi suất ngày ở đây vẫn theo ngày UTC và lệnh đã đóng, như `algo-ml`, để so được số cũ.

## 7. Thay đổi

| Ngày | Đổi gì | Lý do |
|---|---|---|
| | | |
