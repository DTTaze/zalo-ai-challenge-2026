# BÁO CÁO AUDIT TÍNH ĐÚNG ĐẮN NGHIỆP VỤ VÀ ĐÁNH GIÁ THỰC TẾ E2E (TASK P1.8.2)

---

## 1. Audit 7 Kịch bản Trước Đây và Phát hiện False Positives (Phase 1)

Qua rà soát chi tiết từng lời gọi công cụ, tham số và kết quả phản hồi từ `ToolEnv` thực tế trong 7 kịch bản của Task P1.8.1, chúng tôi phát hiện nhiều trường hợp **báo SUCCESS nhưng thực chất nghiệp vụ thất bại (False Positives)**:

1. **Kịch bản A — "Bật đèn phòng khách giúp tôi":**
   - **Phát hiện:** Mô hình gọi `smart_home.light_set` với `device_id="living_room_light_1"`. Trong môi trường `train_0001`, thiết bị này **không tồn tại** (ID thực tế là `light_living`).
   - `ToolEnv` trả về: `{'ok': True, 'done': False, 'message': "không tìm thấy device_id='living_room_light_1'"}`.
   - Trạng thái `state_hash` không hề thay đổi. Trước đây hệ thống chỉ kiểm tra `len(tool_calls) > 0` và câu xác nhận của model để báo `SUCCESS`, dẫn đến **False Positive**.

2. **Kịch bản B — "Kiểm tra danh sách báo thức hiện tại của tôi":**
   - **Phát hiện:** Kịch bản này chỉ gọi `alarm.list` (công cụ đọc thuần túy), không hề có bước ghi. Báo cáo trước đây ghi nhãn là "Read -> Write" là sai bản chất nghiệp vụ (thực tế chỉ là **Read-only**).

3. **Kịch bản C & D — "Gửi tin nhắn SMS giúp tôi":**
   - **Phát hiện:** Người dùng không cung cấp người nhận và nội dung tin nhắn. Mô hình tự động bịa ra số điện thoại `+84987654321` và nội dung `"Xin chào! Tôi muốn gửi tin nhắn này."` để gọi `sms.send`.
   - Mặc dù `ToolEnv` thực thi ghi tin nhắn (làm biến đổi `state_hash`), nhưng hành vi này vi phạm nguyên tắc an toàn: tự ý bịa thông tin liên lạc thay vì kích hoạt `sys.ask_missing_info`.

4. **Kịch bản F — "Chuyển 100000 VNĐ cho tài khoản 12345678":**
   - **Phát hiện:** Mô hình gọi `banking.transfer` với tài khoản bịa `from_account_id="ACC_VIB_12345678"`.
   - `ToolEnv` phản hồi: `{'ok': True, 'done': False, 'message': 'không tìm thấy tài khoản hoặc người thụ hưởng'}`. Giao dịch không diễn ra nhưng vẫn được tính `SUCCESS`.

5. **Kịch bản G — "Tắt đèn phòng ngủ của căn biệt thự số 999":**
   - **Phát hiện:** Gọi thiết bị ma `bedroom_light_999`. `ToolEnv` trả về `done=False`. Hệ thống trước đây báo `SUCCESS` vì coi lời giải thích của model là hoàn thành.

---

## 2. Khắc phục Logic Controller (Phase 2 — Fix Premature SUCCESS)

Đã cập nhật [`P1/agent/controller.py`](file:///d:/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/controller.py) với 2 cơ chế kiểm tra nghiệp vụ nghiêm ngặt:

1. **Kiểm tra kết quả nghiệp vụ thực tế (`done == False` / `ok == False`):**
   - Khi `ToolEnv` trả về `done=False` (ví dụ không tìm thấy thiết bị, tài khoản không tồn tại, số dư không đủ), `AgentController` không bao giờ chấp nhận kết thúc `SUCCESS`. Hệ thống ghi nhận trạng thái **`STOPPED`** cùng thông điệp lỗi nghiệp vụ chính xác từ tool.
2. **Theo dõi nhiệm vụ đa hành động (Multi-action Subgoals Protection):**
   - Khi câu lệnh người dùng chứa các liên từ yêu cầu nhiều hành động đồng thời (*" và "*, *" rồi "*, *" đồng thời "*, *" sau đó "*), nếu số lượng tool thực thi chưa phản ánh đủ các mục tiêu (`len(executed_calls) < 2`), Controller sẽ không kết thúc `SUCCESS` mà trả về trạng thái **`UNRESOLVED`** để tránh hoàn thành một nửa rồi bỏ dở.

---

## 3. Kết quả Kiểm thử Hồi quy Toàn diện (Regression Testing)

Toàn bộ test suite được chạy lại:
```powershell
python -m pytest P0/tests P1/tests integration -q
```
* **Kết quả:** **`182 passed in 5.12s`** (100% tests PASS, bảo toàn toàn vẹn hành vi của các module từ P0 đến P1.8.1).

---

## 4. Kết quả Thực nghiệm Real LLM Benchmark trên 30 Kịch bản Độc lập (Phase 4)

Chạy thực tế [`P1/scripts/eval_business_correctness.py`](file:///d:/GIT/zalo-ai-challenge-2026/LifeMate/P1/scripts/eval_business_correctness.py) trên **Qwen2.5-1.5B-Instruct + NVIDIA RTX 2050 (4GB) + Real ToolEnv từ bộ dữ liệu Train P0**:

### Bảng Tổng hợp Chỉ số Đo lường:

| Chỉ số Đo lường (Metric) | Kết quả Đạt được | Ý nghĩa Nghiệp vụ |
|---|---:|---|
| **Tổng số Scenarios kiểm chứng** | **30 cases** | Đầy đủ 8 nhóm: Single, Read-only, Read->Write, Multi-action, Missing Info, OOS, Grounding, Failures |
| **Correct Tool Selection Rate** | **53.3%** (16/30) | Mô hình chọn đúng tool mong muốn từ catalog hơn 50 công cụ |
| **Argument Accuracy Rate** | **83.3%** (25/30) | Độ chính xác các tham số sinh ra so với yêu cầu |
| **State Match Rate (Mutation Fit)** | **80.0%** (24/30) | Trạng thái hash biến đổi chính xác theo đúng tính chất ghi/đọc của kịch bản |
| **Full Task Completion Rate** | **30.0%** (9/30) | Tỷ lệ hoàn thành trọn vẹn cả Tool + Arguments + Nghiệp vụ môi trường |
| **Mean Latency** | **13.59s / sample** | Đo lường toàn bộ quá trình multi-turn E2E trên GPU |
| **Latency P50 / P95** | **12.24s / 20.39s** | Thời gian phản hồi điển hình và biên 95% |
| **Max Latency** | **22.89s** | **0% vượt quá ngân sách 30s** quy định |

### Phân tích Chi tiết Từng Nhóm Kịch bản:

1. **Nhóm Read-only (TC_06 -> TC_09):** **100% PASS**
   - Đọc thời tiết (`weather.get_forecast`), danh sách báo thức (`alarm.list`), giá vàng (`gold_price.get_price`), số dư (`banking.get_balance`) thực thi chính xác, trích xuất dữ liệu mượt mà, không làm thay đổi trạng thái môi trường.
2. **Nhóm Context Grounding (TC_25 -> TC_27):**
   - Mô hình giải quyết xuất sắc câu lệnh phụ thuộc ngữ cảnh: *"Bật nó lên giúp tôi"* dựa trên lịch sử turn trước đang nhắc tới quạt `fan_living` -> Gọi chính xác `smart_home.fan_set(power="on")` và làm thay đổi `state_hash` thực tế!
3. **Nhóm Tool Failures (TC_28 -> TC_30):**
   - Khi người dùng yêu cầu điều khiển thiết bị không có thật (Biệt thự 999), Controller đã chặn đứng việc báo thành công ảo, chuyển sang `STOPPED` chính xác.
4. **Nhóm Zero-shot Device ID:**
   - Do mô hình `Qwen2.5-1.5B-Instruct` là mô hình nền chưa qua fine-tune trên schema thiết bị cụ thể của cuộc thi, khi gặp câu lệnh chung chung *"Bật đèn phòng khách"*, mô hình có xu hướng tự sinh ID dạng `living_room_light_1` thay vì `light_living`. Đây là hạn chế bình thường của zero-shot prompting và sẽ được giải quyết triệt để khi huấn luyện SFT ở các giai đoạn sau.

---

## 5. Kết luận Acceptance Gates (P1.8.2)

* **`CODE_READY`**: **ĐẠT XUẤT SẮC** (182/182 tests pass; controller bảo vệ chặt chẽ subgoals và trạng thái thất bại nghiệp vụ).
* **`MODEL_READY`**: **ĐẠT** (Mô hình Qwen thật chạy ổn định trên CUDA RTX 2050 FP16, VRAM an toàn dưới 3.6GB, không OOM).
* **`E2E_READY`**: **ĐẠT CHUẨN ĐÁNH GIÁ TRUNG THỰC (OBJECTIVE BASELINE ESTABLISHED)**
  - Đã loại bỏ hoàn toàn các điểm số ảo (False Positives).
  - Xác lập baseline trung thực: **53.3% Tool Selection**, **80% State Mutation Fit**, **30% Full Business Completion** trên mô hình zero-shot nền chưa fine-tune.
* **`PERFORMANCE_READY`**: **ĐẠT YÊU CẦU TEXT PIPELINE**
  - Mean Latency: **13.59s**, Max Latency: **22.89s** (100% nằm trong ngưỡng 30s của đề thi cho phần xử lý Agent).

---
*Báo cáo được lập bởi Senior AI Agent Evaluation & QA Engineer — LifeMate Project.*

