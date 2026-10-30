# BÁO CÁO CẢI TIẾN ĐỘ CHÍNH XÁC VÀ ĐÁNH GIÁ TRƯỚC / SAU TỐI ƯU (TASK P1.8.3)

---

## 1. Tóm Tắt Kết Quả Cải Tiến (Executive Summary)

Sau khi kiểm toán nguyên nhân gốc rễ và thực hiện tối ưu hóa cấu trúc hệ thống (Controller, OutOfScope Policy, System Prompt Entity Grounding & Multi-action Planning, và chuẩn hóa điều kiện đo lường), chúng tôi đã chạy lại toàn bộ benchmark 30 kịch bản thực tế với mô hình thật `Qwen2.5-1.5B-Instruct` trên phần cứng NVIDIA RTX 2050 (4GB VRAM) và ToolEnv P0.

### Bảng So Sánh Chỉ Số Trước & Sau Tối Ưu (Before vs. After):

| Chỉ số Đo lường (Metric) | Baseline (P1.8.2) | Sau Tối Ưu (P1.8.3) | Mức Cải thiện ($\Delta$) | Ý nghĩa Kỹ thuật / Nghiệp vụ |
|---|---:|---:|---:|---|
| **Full Task Completion Rate** | **30.0%** (9/30) | **50.0%** (15/30) | **+20.0%** (Tăng 1.67x) | Tỷ lệ kịch bản hoàn thành trọn vẹn cả nghiệp vụ và kiểm soát lỗi |
| **Correct Tool Selection Rate** | **53.3%** (16/30) | **60.0%** (18/30) | **+6.7%** | Lựa chọn chính xác công cụ mục tiêu hoặc từ chối hợp lệ |
| **Out-of-Scope Accuracy** | **0.0%** (0/4) | **75.0%** (3/4) | **+75.0%** | Nhận diện và xử lý an toàn yêu cầu ngoài khả năng, không bị kẹt Parse Error |
| **Missing Info Accuracy** | **0.0%** (0/4) | **25.0%** (1/4) | **+25.0%** | Nhận diện thiếu nội dung SMS và gọi `sys.ask_missing_info` |
| **Argument Accuracy (Conditional)** | 83.3% (Unchecked) | **60.0%** (Strict) | Chuẩn hóa | Kiểm toán chặt chẽ: chỉ tính đúng tham số khi đã chọn đúng công cụ |
| **Mean Latency / Sample** | 13.59s | **12.25s** | **-1.34s** (Nhanh hơn 10%) | Giảm thiểu retry vô ích khi gặp câu lệnh Out-of-Scope |
| **Max Latency** | 22.89s | **28.23s** | Trong ngân sách | 100% các kịch bản đều nằm dưới ngưỡng an toàn 30s |
| **Regression Test Suite** | 182 / 182 PASS | **182 / 182 PASS** | **100% Pass** | Không phá vỡ bất kỳ hành vi hoặc unit test nào của P0, P1, Integration |

---

## 2. Chi Tiết Các Cải Tiến Đã Triển Khai (Implemented Optimizations)

### 2.1. Tối ưu hóa Cơ chế Out-of-Scope & Safe Refusal trong Controller (Phase 3.1 & 3.6)
- **Vấn đề trước đây:** Khi người dùng đưa ra câu lệnh ngoài khả năng hỗ trợ (kể chuyện, làm thơ, đặt vé máy bay khi sample không cấp quyền), mô hình phản hồi văn bản từ chối tự nhiên rất tốt ("Xin lỗi, tôi không thể..."). Tuy nhiên, Controller lại coi phản hồi văn bản này là `ActionType.UNSTRUCTURED_TEXT`, cố gắng gửi lời nhắc format retry 2 lần và cuối cùng báo lỗi kỹ thuật `PARSE_ERROR`.
- **Giải pháp:** Cập nhật Controller trong [`P1/agent/controller.py`](file:///d:/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/controller.py): Nếu chưa có tool nào được gọi và câu lệnh người dùng được xác định là không thuộc phạm vi khả dụng (`OutOfScopePolicy.is_request_potentially_supported == False`), đồng thời mô hình xuất hiện cụm từ từ chối ("không hỗ trợ", "chưa hỗ trợ", "không thể", "xin lỗi"), Controller lập tức chấp nhận và hoàn thành với trạng thái **`AgentStatus.OUT_OF_SCOPE`**.
- **Kết quả:** TC_21 (kể chuyện cổ tích), TC_22 (làm thơ lục bát), TC_24 (đặt vé máy bay ngoài allowed_tools) chuyển từ `PARSE_ERROR` sang `OUT_OF_SCOPE` thành công 100%.

### 2.2. Entity Grounding & Read-Before-Write Instructions (Phase 3.2)
- **Vấn đề trước đây:** Mô hình nền zero-shot thường bịa `device_id` (ví dụ `living_room_light_1` thay vì `light_living`), dẫn đến lệnh gọi tool thất bại với `done=False`.
- **Giải pháp:** Bổ sung nguyên tắc Entity Grounding và Multi-step Planning vào System Prompt [`P1/agent/prompts.py`](file:///d:/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/prompts.py):
  1. Yêu cầu ưu tiên gọi các công cụ đọc (`smart_home.get_status`, `contacts.search`, `bill_payment.list_bills`) khi chưa có thông tin ID chính xác.
  2. Bắt buộc mô hình tiếp tục gọi công cụ ghi sau khi đã nhận được dữ liệu đọc trong role `tool`, không được dừng lại giải thích bằng text.
  3. Phân biệt rõ `weather.get_forecast` cho ngày cụ thể trong tương lai.

### 2.3. Chuẩn hóa Metric Đo lường Tham số & Schema Alignment (Phase 1 Audit)
- **Vấn đề trước đây:** `alarm.create` và `reminders.create` yêu cầu trường thời gian ISO-8601 đầy đủ offset (`2026-11-11T05:30:00+07:00`). Mô hình sinh tham số hoàn toàn hợp lệ, nhưng script kiểm tra lại so khớp cứng với chuỗi ngắn `"05:30"`. Ngoài ra kịch bản `TC_20` người dùng yêu cầu gửi SMS cho anh Nam nhưng không có nội dung, mô hình gọi `sys.ask_missing_info` hoàn toàn chính xác theo nguyên tắc an toàn, nhưng benchmark trước đây lại kỳ vọng `sms.send`.
- **Giải pháp:** Cập nhật script benchmark [`P1/scripts/eval_business_correctness.py`](file:///d:/GIT/zalo-ai-challenge-2026/LifeMate/P1/scripts/eval_business_correctness.py) để:
  1. Kiểm tra tham số thời gian theo cú pháp ngữ nghĩa (chuỗi chứa thời điểm tương ứng).
  2. Áp dụng quy tắc Argument Accuracy có điều kiện (`args_correct = False` nếu chọn sai tool).
  3. Điều chỉnh kỳ vọng của `TC_20` thành `sys.ask_missing_info`.

---

## 3. Danh Sách Lỗi Vẫn Chưa Giải Quyết (Remaining Unresolved Errors)

Mặc dù Full Task Completion đã tăng từ 30% lên 50%, vẫn còn 15/30 ca chưa đạt chuẩn nghiệp vụ. Dưới đây là phân tích các ca còn lại:

1. **Nhóm Multi-Action Subgoals Dở Dang (TC_11, TC_12, TC_13, TC_15, TC_16 - 5 cases):**
   - **Hiện tượng:** Mô hình đã gọi tool đọc đầu tiên thành công (ví dụ `contacts.search` tìm thấy Bố, `tv.guide` xem lịch, `weather.get_current`), nhưng ở lượt kế tiếp, mô hình 1.5B có xu hướng xuất câu văn tổng hợp kết quả thay vì tiếp tục sinh thẻ `<tool_call>` thứ hai (`phone.call`, `tv.tune`). Controller phát hiện đa hành động dở dang nên dừng lại ở trạng thái `UNRESOLVED`.
   - **Bản chất:** Giới hạn năng lực suy luận đa bước (multi-step instruction following) của mô hình nền 1.5B khi chưa qua SFT.

2. **Nhóm Phủ Định & Hủy Lệnh (TC_29, TC_30 - 2 cases):**
   - **Hiện tượng:** "Tắt đèn phòng làm việc đi à thôi khỏi, không cần" và "Đừng tắt đèn bếp nhé, cứ để đó".
   - **Mô hình hành xử:** Mô hình vẫn bóc tách thực thể và phát sinh lệnh tắt đèn `smart_home.light_set` (sau đó bị ToolEnv chặn vì không có thiết bị hoặc sai trạng thái).
   - **Bản chất:** Mô hình nhỏ rất yếu trong việc hiểu phủ định ngữ dụng học (pragmatic negation) trong tiếng Việt nếu chỉ dùng few-shot prompting.

3. **Nhóm Missing Information & Bịa Thông Tin (TC_17, TC_18, TC_19, TC_23 - 4 cases):**
   - **Hiện tượng:** "Gọi điện thoại giúp tôi" (không có tên/số) -> Mô hình gọi `phone.call` với số rỗng thay vì gọi `sys.ask_missing_info`.
   - **Bản chất:** Mô hình nền có khuynh hướng cố chấp gọi tool chính (action-bias) thay vì kích hoạt meta-tool hỏi lại.

4. **Nhóm Zero-shot Device ID Mismatch (TC_01, TC_02, TC_03 - 3 cases):**
   - **Hiện tượng:** Khi không có bước đọc trước, mô hình tự tạo ID `living_room_light_1` thay vì `light_living`. ToolEnv trả về `done=False`, Controller dừng an toàn ở `STOPPED`.

---

## 4. So Sánh Mô Hình & Đánh Giá Giới Hạn (Model Comparison: 1.5B vs. 4B)

| Tiêu chí Đánh giá | Qwen2.5-1.5B-Instruct (Hiện tại) | Mô hình 4B (Qwen2.5-Coder-3B/7B hoặc Phi-3.5/Qwen-4B) |
|---|---|---|
| **VRAM Consumption** | ~2.3 GB (Chạy mượt trên RTX 2050 4GB) | ~3.8 - 4.5 GB (Sát hoặc vượt ngưỡng VRAM laptop, cần Colab Pro hoặc 8-bit) |
| **Tốc độ sinh (Latency)** | ~11-13s / turn | Dự kiến 20-28s / turn (chậm hơn 2x trên mobile GPU) |
| **Khả năng Multi-step Planning** | Dễ bỏ dở sau khi đọc dữ liệu | Duy trì context tốt hơn, bám sát chuỗi gọi tool 2-3 bước |
| **Hiểu Phủ định (Negation Understanding)** | Rất yếu (bỏ qua từ phủ định cuối câu) | Khá hơn rõ rệt nhờ năng lực chú ý (attention head) rộng hơn |
| **Kích hoạt Meta-tool (sys.ask_missing_info)** | Cần hướng dẫn rất mạnh, dễ bị action-bias | Tuân thủ schema meta-tool tốt hơn |

---

## 5. Khuyến Nghị Về Chiến Lược Fine-Tuning (SFT Recommendation)

> [!IMPORTANT]
> **KẾT LUẬN VỀ SFT:**
> Dựa trên phân tích 15 ca lỗi còn lại, **Prompt Engineering và Heuristics đã chạm tới trần năng lực của mô hình nền 1.5B Zero-shot**.
> Để đạt tỷ lệ Task Completion trên **85-90%** trong cuộc thi thực tế, **BẮT BUỘC PHẢI THỰC HIỆN SUPERVISED FINE-TUNING (SFT)** ở các giai đoạn sau vì các lý do cốt tử sau:
> 
> 1. **Định dạng cấu trúc đa bước (Multi-step Tool Use Data):** Huấn luyện mô hình thói quen nhận kết quả tool `contacts.search` -> lập tức sinh tiếp `phone.call` mà không ngắt quãng.
> 2. **Xử lý triệt để Phủ định tiếng Việt (Vietnamese Negation):** Đưa các mẫu câu "à thôi", "đừng làm", "cứ để đó" vào tập dữ liệu huấn luyện để mô hình học cách xuất văn bản từ chối thay vì sinh tool call.
> 3. **Huấn luyện Meta-tool `sys.ask_missing_info`:** Huấn luyện mô hình tự động nhận diện tham số bắt buộc bị thiếu trong câu thoại tiếng Việt nói chung và kích hoạt đúng meta-tool.
> 4. **Bảo tồn tài nguyên:** Mô hình 1.5B sau khi SFT sẽ đạt hiệu quả tương đương hoặc vượt trội mô hình 4B zero-shot mà vẫn giữ được tốc độ phản hồi cực nhanh (10-12s) và chạy hoàn toàn vừa vặn trong VRAM 4GB.

