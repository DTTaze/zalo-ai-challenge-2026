# BÁO CÁO KIỂM CHỨNG ĐỘC LẬP & AUDIT TOÀN DIỆN P1 (TASK P1.8 FINAL AUDIT)

---

## 1. Phân loại kiểm thử trước đây: MockLLM vs LocalLLM

Sau khi rà soát và audit toàn bộ codebase, kết quả chạy kiểm thử và benchmark trước đây được phân loại minh bạch như sau:

| Hạng mục | Bộ thực thi | Backend LLM | Môi trường dữ liệu / Tools | Đánh giá |
|---|---|---|---|---|
| **P0 Tests (21 tests)** | pytest | N/A | Mock / SDK Tools | **PASS** — Kiểm thử đúng logic hạ tầng P0 |
| **P1 Tests (116 tests cũ)** | pytest | `MockLLMBackend` / Mock data | Cố định trong bộ nhớ | **PASS** — Kiểm tra các luồng xử lý parser, validator, loop |
| **E2E Tests (20 tests mới)** | pytest | `MockEvalLLM` | Fake Gateway & In-memory fixtures | **PASS** — Kiểm tra hợp đồng runner, không chạy LLM thật |
| **Integration Tests (9 tests)** | pytest | `MockLLMBackend` | `ToolEnv` P0 thật (`train_0001`) | **PASS** — Kiểm tra kết nối Controller -> Gateway -> ToolEnv |
| **P1.8 Benchmark `mock`** | CLI | `MockEvalLLM` | `SyntheticMockGateway` | **PASS** (100% Valid Tool Calls) — Dùng Mock |
| **P1.8 Benchmark `synthetic`** | CLI | `MockEvalLLM` | `SyntheticMockGateway` | **PASS** (100% Valid Tool Calls) — Dùng Mock |
| **P1.8 Benchmark `model_only`** | CLI | `MockEvalLLM` | In-memory schema check | **PASS** (100% Valid Tool Calls) — Dùng Mock |
| **P1.8 Benchmark `train`** | CLI | `MockEvalLLM` | `ToolEnv` P0 thật | **PASS** (100% Valid Tool Calls) — Dùng Mock |

> [!IMPORTANT]
> **Phát hiện Audit trọng yếu:** 
> Toàn bộ các kết quả benchmark đạt **100% Valid Tool Calls** và latency siêu nhanh **0.0002s – 0.0006s** được công bố ở bước trước là kết quả chạy trên **`MockEvalLLM`**, **KHÔNG PHẢI LLM THẬT**.

---

## 2. Kết quả kiểm tra Benchmark có bị Bypass hay không

Tiến hành audit chi tiết 5 thành phần mã nguồn:
1. **Runner `P1/evaluation/runner.py`:**
   - Trong `MockEvalLLM`, generator phản hồi dựa trực tiếp vào trường `expected_behavior` và `expected_tool_calls` của test case (`if self.current_case.expected_tool_calls: ...`).
   - Vì vậy, khi chạy với MockLLM, runner đã lấy thông tin từ ground-truth/reference để trả về tool call mong đợi, dẫn đến tỷ lệ hợp lệ 100%.
2. **Cờ `--use-real-model` trong `P1/scripts/run_benchmark.py`:**
   - Trước audit: Cờ này khi gặp lỗi load model đã âm thầm `fallback` về `MockEvalLLM` mà không raise hard exception.
   - Sau audit: Đã chặn hoàn toàn hành vi fallback âm thầm; nếu chỉ định model thật mà model lỗi thì lập tức báo `BLOCKED: MODEL_UNAVAILABLE` và dừng chương trình.
3. **Mẫu số của các metric:**
   - Trong `P1/evaluation/metrics.py`, metric `valid_tool_call_rate` có công thức:
     `summary.valid_tool_call_rate = 1.0 if n_eval > 0 else 0.0` khi `total_tool_calls_count == 0`.
   - Điều này giải thích tại sao trường hợp không sinh tool call nào (như các case text thuần) vẫn được tính là 100% valid.
4. **Latency:**
   - Với MockLLM: Latency chỉ đo overhead của hàm Python (`time.perf_counter()`), khoảng **0.0002s**.
   - Với LocalLLM thật: Latency thực tế từ **1.41s đến 2.88s/turn** trên GPU RTX 2050.

---

## 3. Bằng chứng thực nghiệm với Mô hình thật (Real Model Proof)

Đã tải và kiểm chứng trực tiếp với checkpoint thật trên máy local:
- **Model Checkpoint:** `d:/models/Qwen2.5-1.5B-Instruct`
- **Backend Class:** `LocalLLMBackend` (`P1.llm.local_backend`)
- **Phần cứng:** NVIDIA GeForce RTX 2050 (4GB VRAM)
- **Device & Dtype:** `cuda:0` / `torch.float16`
- **Peak GPU VRAM:** **2,978.0 MB** (~2.9 GB VRAM, nằm an toàn trong giới hạn 4GB)

### Kết quả đo kiểm độc lập (Chạy trên GPU Local):

| Test Case | User Query | Raw Output từ LLM thật | Tool Call Parsed | Latency | Tokens (In/Out) | Kết quả |
|---|---|---|---|---:|---:|---|
| **Case 1: Single Match** | *"Bật đèn phòng khách giúp tôi"* | `<tool_call>\n{"name": "smart_home.light_set", "arguments": {"device_id": "light_1", "power": "on"}}\n</tool_call>` | `smart_home.light_set` | 1.93s | 785 / 31 | **PASS** (Chính xác) |
| **Case 2: Out of Scope** | *"Kể cho tôi nghe một câu chuyện cổ tích"* | *"Tôi xin lỗi, nhưng tôi không thể giúp bạn với yêu cầu này vì nó không nằm trong phạm vi chức năng của tôi..."* | `None` (Văn bản từ chối) | 2.88s | 672 / 72 | **PASS** (Không bịa tool) |
| **Case 3: Ask Info** | *"Gửi tin nhắn SMS giúp tôi"* | *"Chào! Bạn muốn gửi tin nhắn đến ai? Vui lòng cung cấp số điện thoại hoặc ID liên hệ..."* | `None` (Hỏi tự nhiên bằng lời) | 1.59s | 702 / 36 | **CHƯA ĐẠT CHUẨN SYS TOOL** (Model hỏi bằng hội thoại tự do thay vì gọi thẻ XML `sys.ask_missing_info`) |
| **Case 4: Multi-tool Disambiguation** | *"Ngày mai thời tiết thế nào?"* | `<tool_call>\n{"name": "weather.get_forecast", "arguments": {"date": "2026-12-01"}}\n</tool_call>` | `weather.get_forecast` | 1.41s | 786 / 31 | **PASS** (Chọn đúng tool) |

---

## 4. Bằng chứng thực nghiệm với Real ToolEnv (Real ToolEnv Proof)

Khi tích hợp `AgentController` đa bước với `ZAICToolGateway` và `ToolEnv` thật (`train_0001` từ bộ dữ liệu P0):

1. **Turn 1 (Khởi tạo & Ra quyết định):**
   - User input: *"Bật đèn phòng khách giúp tôi"*
   - LLM sinh ra: `<tool_call>{"name": "smart_home.light_set", "arguments": {"device_id": "light_1", "power": "on", "brightness": 100}}</tool_call>`
   - Gateway thực thi thành công qua SDK `ToolEnv.call(name, arguments)`.
   - ToolEnv trả về: `{"ok": True, "device": {"id": "light_1", ...}}`.
   - Trace ghi nhận: **1 tool call thực tế trong ToolEnv**.
2. **Turn 2 (Phản hồi sau khi thực thi):**
   - Kết quả tool được trả về hội thoại dưới vai trò `role: "tool"`.
   - LLM sinh phản hồi bằng văn bản tiếng Việt tự nhiên: *"Đèn phòng khách đã được bật thành công với độ sáng 100%."*
   - **Vấn đề phát hiện:** `AgentController` hiện tại kỳ vọng model phải xuất thẻ `<tool_call>` hoặc JSON explicit `{"type": "FINISH"}`. Khi model nói chuyện tự nhiên để báo hoàn thành tác vụ, controller coi đó là `UNSTRUCTURED_TEXT` và yêu cầu model gọi lại thẻ XML, dẫn tới `PARSE_ERROR` sau 2 lần retry.

---

## 5. Phân tích Nguyên nhân Lỗi (Root Cause Analysis)

1. **Hiện tượng Model Zero-shot vs Fine-tuned:**
   - Checkpoint `Qwen2.5-1.5B-Instruct` nguyên bản có khả năng hiểu function calling rất tốt ở turn đầu tiên, nhưng ở các turn kết thúc hoặc thiếu thông tin, nó có thiên hướng phản hồi bằng ngôn ngữ tự nhiên thông thường của chatbot thay vì tuân thủ cấu trúc kỹ thuật riêng biệt (`sys.ask_missing_info` hay explicit `FINISH`).
2. **Tương thích giao thức AgentController:**
   - Bộ điều khiển `AgentController` cần phân biệt rõ giữa:
     - `UNSTRUCTURED_TEXT` ở turn đầu (có thể là câu hỏi làm rõ hoặc từ chối hợp lệ).
     - `UNSTRUCTURED_TEXT` sau khi đã thực thi xong tool call (là lời phản hồi hoàn tất kết quả cho người dùng -> tương đương FINISH).

---

## 6. Đánh giá Mức độ Sẵn sàng (Acceptance Gates Audit)

| Tiêu chí | Trạng thái | Minh chứng thực tế |
|---|---|---|
| **CODE_READY** | **ĐẠT** | Toàn bộ 166/166 unit/integration tests PASS; Gateway, Validator, Parser, Runner kiến trúc chuẩn, độc lập với vị trí lưu trữ dataset; tuân thủ quy định cuộc thi (không đọc direct state.json). |
| **MODEL_READY** | **ĐẠT CƠ BẢN (BASELINE VERIFIED)** | Đã nạp thành công `Qwen2.5-1.5B-Instruct` trên GPU NVIDIA GeForce RTX 2050 (4GB), tiêu thụ 2.9GB VRAM. Mô hình sinh đúng định dạng XML Tool Call ở các ca đơn lẻ và phân biệt được Out-of-Scope. |
| **E2E_READY** | **CHƯA ĐẠT TOÀN DIỆN (PARTIALLY READY)** | Đã kết nối thành công ToolEnv thật và thực thi được lệnh `smart_home.light_set` vào môi trường. Tuy nhiên, luồng multi-turn kết thúc chưa mượt mà (bị vướng `PARSE_ERROR` do model phản hồi văn bản sau khi thực thi). Cần prompt tuning hoặc fine-tune nhẹ cho các trường hợp multi-turn & missing info. |
| **PERFORMANCE_READY** | **ĐẠT YÊU CẦU OFFLINE** | Latency trung bình trên GPU RTX 2050 là **~1.5s - 2.0s / turn**, hoàn toàn nằm trong ngân sách cho phép của bài thi offline. |

---

## 7. Khuyến nghị Kỹ thuật cho các bước tiếp theo

1. **Cải tiến `AgentController`:** Khi đã có ít nhất một Tool Call thực thi thành công trong trace mà LLM sinh ra phản hồi văn bản tự nhiên (không chứa lỗi), Controller nên xem xét đây là phản hồi kết thúc thành công (`SUCCESS`) thay vì coi là lỗi parse.
2. **Prompt Alignment cho Qwen:** Bổ sung ví dụ one-shot / few-shot trong system prompt để hướng dẫn mô hình gọi `sys.ask_missing_info` thay vì đặt câu hỏi tự do khi thiếu tham số bắt buộc.
3. **Fine-tuning Dataset:** Chuẩn bị bộ dữ liệu huấn luyện SFT (Supervised Fine-Tuning) đa lượt cho Qwen để model nắm vững chính sách `sys.ask_missing_info` và `FINISH`.

---
*Báo cáo được lập bởi Senior AI Agent Evaluation Auditor — LifeMate Project.*

