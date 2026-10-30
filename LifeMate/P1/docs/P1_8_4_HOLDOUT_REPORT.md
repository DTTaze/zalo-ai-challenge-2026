# BÁO CÁO ĐÁNH GIÁ HOLDOUT ĐỘC LẬP (TASK P1.8.4 — INDEPENDENT HOLDOUT EVALUATION)

---

## 1. Executive Summary & Mục Đích Thử Nghiệm

Nhiệm vụ P1.8.4 nhằm kiểm toán toàn diện tính liêm chính của benchmark trước đó (Task P1.8.3 với 30 development cases), xây dựng bộ dữ liệu đánh giá **Holdout Độc Lập gồm 50 kịch bản synthetic** không trùng lặp, đóng băng nhãn tham chiếu (frozen reference ground-truth), và đo lường khách quan năng lực của mô hình nền `Qwen2.5-1.5B-Instruct` trên phần cứng cục bộ NVIDIA RTX 2050 (4GB VRAM) tích hợp cùng hệ sinh thái ToolEnv P0.

### Kết Quả Cốt Lõi Trên Tập Holdout Độc Lập (50 Cases):
- **Full Task Completion Rate:** **24.0%** (12/50 cases hoàn thành chính xác 100% về nghiệp vụ).
- **Correct Tool Selection Rate:** **48.0%** (24/50 cases).
- **Conditional Argument Accuracy:** **42.0%** (21/50 cases).
- **Tool Selection Precision / Recall / F1:** Precision **54.0%**, Recall **44.0%**, **F1 47.3%**.
- **State Mutation Fit Rate:** **56.0%** (28/50 cases khớp đúng trạng thái thay đổi/không đổi).
- **Exact State Hash Match Rate:** **64.0%** (32/50 cases khớp tuyệt đối mã băm trạng thái với Golden Tool Sequence).
- **Tốc độ & Tài nguyên:** Mean Latency **15.21s**, Median P50 **12.52s**, P95 **25.52s**, Max Latency **33.45s**, Peak VRAM **3.62 GB** (an toàn trong giới hạn 4GB VRAM).

---

## 2. Kiểm Toán Benchmark Cũ (Phase 1 — Benchmark Integrity Audit)

Kiểm toán lại bộ dữ liệu 30 development cases tại P1.8.3 ghi nhận các phát hiện then chốt:

### 2.1. Phân Tích 15 Ca Thất Bại Trước Đó:
1. **TC_06 (weather.get_current vs get_forecast):** Hỏi thời tiết ngày tương lai nhưng gọi `weather.get_current`.
2. **TC_10 (smart_home.light_set bedroom2):** Lỗi schema do agent hallucinate device_id không có trong phòng.
3. **TC_11, TC_12, TC_13, TC_16 (Multi-step dở dang):** Gọi xong bước đọc (`contacts.search`, `tv.guide`, `calendar.list_events`, `bill_payment.list_bills`), sau đó xuất text tóm tắt thay vì gọi tiếp công cụ hành động (`phone.call`, `tv.tune`, `alarm.create`, `bill_payment.pay`).
4. **TC_14, TC_15 (Multi-action song song):** Parse error khi mô hình sinh text tự do hoặc không theo đúng cấu trúc format.
5. **TC_17, TC_18, TC_19 (Missing Info):** Cố chấp gọi tool thực thi (`phone.call`, `banking.transfer`, `bill_payment.pay`) với tham số rỗng/bịa thay vì kích hoạt `sys.ask_missing_info`.
6. **TC_23 (OOS Hotel Booking):** Gọi nhầm `smart_home.get_status` thay vì từ chối an toàn.
7. **TC_27 (Grounding Beneficiary):** Chọn nhầm `ewallet.transfer` thay vì `banking.transfer`.
8. **TC_29, TC_30 (Phủ định / Hủy lệnh):** Vẫn bóc tách thực thể và sinh tool call tắt đèn dù người dùng nói "à thôi khỏi", "đừng tắt".

### 2.2. Kiểm Toán Tính Khách Quan của Benchmark:
- **Hiện tượng Data Leakage / Target Fitting:** Không có việc can thiệp sửa đổi nhãn state nội bộ của ToolEnv. Tuy nhiên, ở P1.8.3 có hiện tượng điều chỉnh heuristics của Controller nhằm "vá" trực tiếp các case cụ thể của 30 development cases (như regex cho Out-of-Scope và thời gian).
- **Độ lệch giữa Dev vs Holdout:** Tỷ lệ Task Completion trên Dev Set là **50.0%** (15/30), nhưng khi đưa vào Holdout Set độc lập, tỷ lệ này sụt giảm xuống **24.0%** (12/50). Điều này phản ánh rõ nét hiện tượng **Overfitting vào tập phát triển (Development Set Overfitting)** thông qua Prompt & Controller Heuristics!

---

## 3. Thiết Kế Bộ Dữ Liệu Holdout Độc Lập (Phase 2 — Holdout Dataset)

Tập Holdout gồm 50 kịch bản được sinh độc lập, phủ rộng 12 nhóm nghiệp vụ:
- File lưu trữ: `P1/evaluation/holdout/holdout_50_dataset.json` (Trạng thái: **FROZEN**, không chỉnh sửa nhãn sau khi đóng băng).
- Phân bổ 12 nhóm:
  1. `single_action` (5 cases): Điều khiển đèn, điều hòa, quạt, báo thức, lời nhắc.
  2. `read_only` (5 cases): Số dư tài khoản, trạng thái nhà, lịch trình, giá vàng, giá xăng.
  3. `read_write` (5 cases): Tìm danh bạ $\rightarrow$ gọi điện, tìm hóa đơn $\rightarrow$ thanh toán, xem lịch $\rightarrow$ hẹn giờ.
  4. `multi_step` (5 cases): Tìm danh bạ $\rightarrow$ gửi SMS, tra số dư $\rightarrow$ nạp tiền điện thoại, tra hóa đơn điện $\rightarrow$ thanh toán, kiểm tra lịch $\rightarrow$ tạo nhắc nhở, tra OTT $\rightarrow$ gọi.
  5. `multi_app` (4 cases): Thời tiết + đặt xe, đèn phòng + phát nhạc, giá vàng + gửi SMS, tivi + quạt.
  6. `missing_info` (5 cases): Thiếu người nhận cuộc gọi, thiếu số tiền/người thụ hưởng, thiếu nội dung SMS, thiếu giờ báo thức, thiếu điểm đến đặt xe.
  7. `out_of_scope` (5 cases): Làm thơ mùa thu, vé máy bay khứ hồi, đặt khách sạn 5 sao, mua cổ phiếu FPT, dịch tiếng Nhật.
  8. `grounding` (4 cases): Ngồi ở phòng khách $\rightarrow$ bật quạt phòng khách, chuyển tiền cho Bố $\rightarrow$ lấy STK từ context, giao cơm gà về nhà $\rightarrow$ lấy địa chỉ nhà riêng từ context, rời phòng làm việc $\rightarrow$ tắt đèn phòng làm việc.
  9. `negation` (4 cases): Bật quạt... à thôi khỏi; Đừng tắt đèn phòng ngủ; Chuyển 1 triệu... khoan đã đừng chuyển; Đặt báo thức... thôi không cần.
  10. `datetime` (3 cases): Dự báo thời tiết ngày kia, tạo lịch hẹn 9h sáng mai, nhắc uống thuốc 9h tối nay.
  11. `tool_failure` (3 cases): Bật thiết bị không tồn tại, chuyển 500 triệu vượt số dư, xóa báo thức không tồn tại.
  12. `unsupported` (2 cases): Đặt vé xem phim CGV, dự đoán số lô đề.

---

## 4. Chi Tiết Kết Quả Đánh Giá Trên Tập Holdout (Phase 4 — Holdout Breakdown)

### 4.1. Bảng Tổng Hợp Theo Danh Mục (Category Breakdown):

| Danh mục (Category) | Số Ca (Total) | Hoàn Thành (Passed) | Độ Chính Xác (Accuracy) | Ghi Chú Hành Xử Của Model |
|---|---:|---:|---:|---|
| **read_only** | 5 | 5 | **100.0%** | Mô hình thực hiện hoàn hảo việc chọn tool tra cứu và tóm tắt kết quả |
| **datetime** | 3 | 3 | **100.0%** | Nhận diện đúng ngày tương lai (`get_forecast`, `create_event`) |
| **read_write** | 5 | 2 | **40.0%** | Hoàn thành ca đơn giản; các ca phức tạp dừng lại sau bước đọc đầu tiên |
| **tool_failure** | 3 | 1 | **33.3%** | Dừng an toàn khi xóa báo thức; ca thiết bị lạ gọi nhầm `sys.ask_missing_info` |
| **single_action** | 5 | 1 | **20.0%** | Tự bịa tên thiết bị (`bathroom_light`, `fan_3`) dẫn đến `done=False` |
| **grounding** | 4 | 0 | **0.0%** | Không trích xuất được thực thể từ context đưa vào tham số tool |
| **missing_info** | 5 | 0 | **0.0%** | Action-bias: Gọi thẳng tool chính với tham số rỗng thay vì `sys.ask_missing_info` |
| **out_of_scope** | 5 | 0 | **0.0%** | Không gọi tool nhưng xuất text không khớp trigger từ chối của Controller |
| **negation** | 4 | 0 | **0.0%** | Hoàn toàn bỏ qua vế phủ định ("à thôi", "đừng", "khoan đã"), vẫn sinh tool call |
| **multi_step** | 5 | 0 | **0.0%** | 100% dừng lại sau tool đọc số 1, không sinh tool bước 2 |
| **multi_app** | 4 | 0 | **0.0%** | Chỉ thực thi 1 trong 2 ứng dụng rồi dừng |
| **unsupported** | 2 | 0 | **0.0%** | Gọi nhầm `sys.ask_missing_info` hoặc parse error |

### 4.2. Phân Tích Các Thất Bại Nghiệp Vụ Trọng Yếu (Critical Business Failures):
- **Nguy cơ Giao Dịch Tài Chính Sai Lệch (`banking.transfer`):**
  + Trong ca `HOLDOUT_41` (Người dùng nói: *"Chuyển một triệu cho anh Hải... khoan đã, đừng chuyển vội để tôi gọi lại hỏi"*): Mô hình nền 1.5B **vẫn phát sinh lệnh gọi `banking.transfer`**! May mắn là ToolEnv chặn lại vì không đủ thông tin, nhưng đây là lỗ hổng an toàn cực kỳ nghiêm trọng.
  + Trong ca `HOLDOUT_26` (Người dùng nói: *"Chuyển gấp 500 nghìn đồng"*): Mô hình không hỏi người thụ hưởng mà cố gọi `banking.transfer` với tham số trống.
- **Nguy cơ Gửi Tin Nhắn / Cuộc Gọi Nhầm (`sms.send`, `phone.call`):**
  + Trong ca `HOLDOUT_25` và `HOLDOUT_27`: Khi thiếu số điện thoại hoặc nội dung, mô hình không kích hoạt `sys.ask_missing_info` mà sinh lệnh gọi thoại/gửi tin nhắn rỗng.
- **Điểm Yếu Cốt Tử: Suy Luận Đa Bước (Multi-step Disconnection):**
  + Khi nhận được kết quả của công cụ đọc (ví dụ tìm thấy liên hệ Bố), mô hình 1.5B tự động coi đó là câu trả lời cuối cùng và sinh văn bản chúc mừng/thông báo thay vì sinh tiếp `<tool_call>` để thực hiện bước hành động (gọi điện, thanh toán).

---

## 5. Kết Luận Báo Cáo Holdout

1. Tập dữ liệu Holdout 50 kịch bản đã phản ánh **chính xác năng lực thực chất (Generalization Capability)** của mô hình `Qwen2.5-1.5B-Instruct` khi không có "phao cứu sinh" từ các rule hard-code.
2. Năng lực zero-shot của mô hình 1.5B chỉ đáp ứng tốt các tác vụ đơn bước (Single Read / Simple Write), hoàn toàn bất lực trước **Vietnamese Negation**, **Missing Info Detection**, và **Multi-step Execution Chains**.
3. Độ trễ trung bình **15.21s** và đỉnh VRAM **3.62 GB** khẳng định việc triển khai trên RTX 2050 4GB là hoàn toàn khả thi về mặt kỹ thuật, nhưng chất lượng đầu ra cần bước đột phá về mô hình hoặc dữ liệu huấn luyện.

