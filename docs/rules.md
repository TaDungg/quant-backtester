# Rules — v2 (2026-12-06)

Mọi lệnh trên khung **H1**. Tín hiệu tính trên giá **bid** lúc nến `t` đóng; lệnh vào ở **open nến t+1**.

## 1. Định nghĩa chỉ báo
- `EMA(n)` = `close.ewm(span=n, adjust=False).mean()` trên close bid
- `ATR(14)` = Wilder: `TR.ewm(alpha=1/14, adjust=False).mean()`, TR = max(high − low, |high − close[t-1]|, |low − close[t-1]|)
- `RSI(14)` = Wilder: lãi TB và lỗ TB làm mượt bằng `ewm(alpha=1/14, adjust=False)`
- Bỏ 600 nến đầu (3 × 200) trước khi giao dịch để EMA200 ổn định 
- Lý do ghi rõ: cùng trend rule trên EURUSD H1 2020, ATR Wilder → 51 lệnh / +696 pip; ATR SMA → 56 lệnh / +547 pip (−21%)

## 2. Trend following
**Long entry:** `EMA20 > EMA50 > EMA200` & `Close[t] > EMA20` & `EMA50[t] > EMA50[t-5]`
**Long exit:** `EMA20 < EMA50`
**Long stop:** `Entry − 2 × ATR[t]`

**Short entry:** `EMA20 < EMA50 < EMA200` & `Close[t] < EMA20` & `EMA50[t] < EMA50[t-5]`
**Short exit:** `EMA20 > EMA50`
**Short stop:** `Entry + 2 × ATR[t]`

## 3. Mean reversion
> Bản v2, giữ để tham khảo. Code dùng bản v3: [mr_rules.md](mr_rules.md).

**Long entry:** `Close[t] > EMA200` & `EMA200[t] > EMA200[t-24]` & `RSI[t-1] <= 30` & `RSI[t] > 30` & `Close[t] < EMA20`
**Long exit:** `Close[t] >= EMA20` | `RSI[t] >= 55` | giữ đủ 12 nến
**Long stop:** `Entry − 2 × ATR[t]`

**Short entry:** `Close[t] < EMA200` & `EMA200[t] < EMA200[t-24]` & `RSI[t-1] >= 70` & `RSI[t] < 70` & `Close[t] > EMA20`
**Short exit:** `Close[t] <= EMA20` | `RSI[t] <= 45` | giữ đủ 12 nến
**Short stop:** `Entry + 2 × ATR[t]`

**Đếm nến giữ lệnh:** nến vào lệnh (vào ở open của nó) = nến 1. Nến 12 đóng mà chưa thoát → thoát ở open nến 13.
Ví dụ: tín hiệu nến 08:00 → vào open 09:00 → nến 09:00 … 20:00 = 12 nến → thoát open 21:00.

## 4. Vòng đời lệnh (áp cho cả hai strategy)
1. **Tối đa 1 vị thế trên mỗi công cụ**, tính chung cả hai strategy. Đang có lệnh thì bỏ qua mọi tín hiệu vào khác trên công cụ đó (tránh nhân đôi rủi ro: cùng công cụ, cùng chiều ≈ tương quan 1).
2. **Thứ tự xử lý mỗi nến `t`:**
   - (a) Trong nến: kiểm stop. Long: `low_bid[t] <= stop`. Short: `high_ask[t] >= stop`. Chạm → đóng lệnh ngay, **stop luôn đi trước exit**.
   - (b) Khi nến đóng: nếu còn lệnh và điều kiện exit đúng → thoát ở open nến t+1. Nến này không xét vào lệnh mới.
   - (c) Khi nến đóng: nếu không có lệnh và điều kiện entry đúng → vào ở open nến t+1.
3. **Vào lại:** được — điều kiện entry là **trạng thái**, đúng lúc nến đóng là vào (kể cả ngay sau khi dính stop ở nến đó).
4. **Giá khớp:**
   - Long: vào ở **ask**, thoát / stop ở **bid**. Short: vào ở **bid**, thoát / stop ở **ask**.
   - Stop khớp ở giá stop; nếu open **gap qua stop** → khớp ở open (long: `min(open, stop)`, short: `max(open, stop)`).
5. **Stop cố định:** ATR lấy tại nến tín hiệu `t`, không dời stop trong lúc giữ lệnh.

## 5. Bộ lọc
- Không vào lệnh nếu nến vào lệnh (t+1) mở lúc **16:00 hoặc 17:00 giờ New York** (spread EURUSD rộng nhất: 2.76 / 2.97 pip so với TB 0.66 — đo ở W2-S3). Lệnh đang giữ vẫn thoát bình thường.

## 6. Sizing
- Rủi ro **0.5% vốn mỗi lệnh**
- Khối lượng = `0.5% × vốn / (|entry − stop| × giá trị 1 đơn vị giá của 1 lot)`.

## 7. Bảng tham số
| # | Strategy | Tham số | Giá trị | Vì sao chọn |
|---|---|---|---|---|
| 1 | Trend | EMA nhanh | 20 | phổ biến, chưa kiểm chứng |
| 2 | Trend | EMA giữa | 50 | phổ biến, chưa kiểm chứng |
| 3 | Trend | EMA chậm | 200 | phổ biến, chưa kiểm chứng |
| 4 | Trend | độ dốc EMA50 (số nến lùi) | 5 | chưa có lý do |
| 5 | Trend | ATR chu kỳ | 14 | mặc định của nền tảng |
| 6 | Trend | hệ số stop | 2 | chưa có lý do |
| 7 | MR | RSI chu kỳ | 14 | mặc định của nền tảng |
| 8 | MR | ngưỡng quá bán / quá mua | 30 / 70 (đối xứng = 1 tham số) | phổ biến |
| 9 | MR | ngưỡng thoát RSI | 55 / 45 (đối xứng = 1 tham số) | chưa có lý do |
| 10 | MR | EMA xu hướng | 200 | phổ biến |
| 11 | MR | độ dốc EMA200 (số nến lùi) | 24 | = 1 ngày H1 |
| 12 | MR | EMA "giá trị trung bình" | 20 | phổ biến |
| 13 | MR | ATR chu kỳ | 14 | mặc định |
| 14 | MR | hệ số stop | 2 | chưa có lý do |
| 15 | MR | giữ tối đa | 12 nến | chưa có lý do |
| 16 | Chung | giờ bỏ vào lệnh | 16–17 NY | đo spread W2-S3 |
| 17 | Chung | rủi ro mỗi lệnh | 0.5% | Monte Carlo W3-S3 |

**Tổng: 15 tham số tín hiệu (6 trend + 9 MR) + 2 tham số chung.** Chưa tính các lựa chọn thiết kế cũng là bậc tự do: khung H1, EMA thay vì SMA, Wilder thay vì SMA, giá close bid.
Các số "chưa có lý do" là chỗ dễ bị khớp quá (ch.3 Fitting): **không tối ưu chúng trên dữ liệu đã xem**.

## 8. Chữ mơ hồ → điều kiện đo được
| Khi trade bằng mắt | Điều kiện đo được |
|---|---|
| "Xu hướng tăng rõ" | `EMA20 > EMA50 > EMA200` & `EMA50[t] > EMA50[t-5]` |
| "Giá còn khỏe, chưa hồi" | `Close[t] > EMA20` |
| "Hết xu hướng" | `EMA20 < EMA50` |
| "Quá bán rồi bật lại" | `RSI[t-1] <= 30` & `RSI[t] > 30` |
| "Giá đã về trung bình" | `Close[t] >= EMA20` hoặc `RSI >= 55` |
| "Kẹt lâu quá thì thôi" | giữ đủ 12 nến |
| "Stop ngoài vùng nhiễu" | `2 × ATR(14)` |
| "Giờ thanh khoản xấu" | open nến vào lệnh lúc 16:00 / 17:00 NY |
