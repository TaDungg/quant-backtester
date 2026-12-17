## 3. Mean reversion (v3, 2026-12-13)
Thay đổi so với v2 (2026-12-12): bỏ `Close >= EMA20` / `Close <= EMA20` ở exit (entry không còn điều kiện EMA20 → exit EMA20 làm lệnh thoát sau 1 nến).

**Long entry:** `Close[t] > EMA200` & `EMA200[t] > EMA200[t-24]` & `RSI(n)[t-1] <= 30` & `RSI(n)[t] > 30`
**Long exit:**  `RSI(n)[t] >= 55` | giữ đủ max_hold nến
**Long stop:** `Entry − k × ATR14[t]`

**Short entry:** `Close[t] < EMA200` & `EMA200[t] < EMA200[t-24]` & `RSI(n)[t-1] >= 70` & `RSI(n)[t] < 70`
**Short exit:** `RSI(n)[t] <= 45` | giữ đủ max_hold nến
**Short stop:** `Entry + k × ATR14[t]`

Không vào lệnh nếu nến khớp (t+1) mở lúc 16–17h NY (giờ t+1 lấy từ lịch).

**Tham số tối ưu lại trong walk-forward (27 tổ hợp, chung mọi mã):**
| Tham số | Lưới |
|---|---|
| n (chu kỳ RSI) | 7, 10, 14 |
| max_hold (nến) | 6, 12, 24 |
| k (hệ số stop ATR14) | 1.5, 2, 3 |

Cố định: EMA200, độ dốc 24 nến, ATR14, ngưỡng RSI 30/70 vào · 55/45 ra, bộ lọc giờ, rủi ro mỗi lệnh.
