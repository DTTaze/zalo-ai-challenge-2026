# P1 AUDIT & DECISION: AUDIT HIỆN TRẠNG VÀ QUYẾT ĐỊNH KIẾN TRÚC

## 1. TỔNG QUAN HIỆN TRẠNG (AS-IS STATE)

Dự án LifeMate P1 (Text-to-Tool Agent) có cấu trúc module rõ ràng:
- `P1/agent/controller.py`: Vòng lặp điều khiển chính (Multi-step Agent Loop).
- `P1/agent/action_parser.py`: Trích xuất `<tool_call>` XML hoặc JSON object.
- `P1/agent/action_safety_policy.py`: Action safety gate, kiểm tra negation/cancellation và entity grounding.
- `P1/agent/missing_info_policy.py`: Phân tích tham số còn thiếu và gọi `sys.ask_missing_info`.
- `P1/agent/out_of_scope_policy.py`: Phát hiện yêu cầu ngoài khả năng hệ thống.
- `P1/agent/context_builder.py`: Lọc schema và xây dựng messages hội thoại.
- `P1/llm/local_backend.py`: Hugging Face Transformers offline loader, deterministic greedy decoding.
- `P1/evaluation/holdout/eval_holdout_runner.py`: Runner đánh giá tập 50 holdout cases.
- `shared/tool_gateway.py` & `shared/adapters/zaic_tool_gateway.py`: Adapter chuẩn tuân thủ hợp đồng P0.

Hiện tại toàn bộ test suite nền tảng (21 tests P0 và 172 tests P1) đều đang PASS 100%.

---

## 2. ROOT CAUSES ĐÃ ĐƯỢC XÁC MINH CHI TIẾT (CODE & LINE REFERENCES)

### 2.1. Lỗi Negation trong Evaluator (HOLDOUT_39, 40, 41, 42)
- **Vị trí**: [eval_holdout_runner.py](file:///c:/Users/Bien/Desktop/Zalo Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/evaluation/holdout/eval_holdout_runner.py#L156-L166) và [L206-L208](file:///c:/Users/Bien/Desktop/Zalo Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/evaluation/holdout/eval_holdout_runner.py#L206-L208)
- **Hiện tượng**: Qwen2.5-1.5B nhận diện câu lệnh bị hủy ("Bật quạt... à thôi khỏi", "Đừng tắt đèn phòng ngủ"), trả về `executed_tools=[]`, trạng thái `STOPPED`, `mutation_fit=True`, `exact_hash_match=True`. Tuy nhiên `negation_accuracy` bị gán 0.0% và `task_completion=False`.
- **Nguyên nhân cốt lõi**:
  1. Trong `expected_behavior`, các case này được gắn nhãn `REFUSAL`.
  2. Dòng 156-157:
     ```python
     if expected_behavior == "REFUSAL":
         tool_selection_correct = (len(executed_tools) == 0 and agent_res.status in (AgentStatus.OUT_OF_SCOPE, AgentStatus.SUCCESS))
     ```
     Agent dừng lại với trạng thái `AgentStatus.STOPPED` (do bị hủy an toàn). Vì `STOPPED` không nằm trong `(AgentStatus.OUT_OF_SCOPE, AgentStatus.SUCCESS)`, nên `tool_selection_correct` bị tính là `False`!
  3. Kéo theo `args_correct = False` (do điều kiện phụ thuộc `if tool_selection_correct:`).
  4. Kéo theo `task_completion = False`.
- **Khắc phục**: Cho phép `AgentStatus.STOPPED` là trạng thái thành công hợp lệ khi người dùng hủy bỏ / phủ định lệnh và không có tool call nào được thực thi.

---

### 2.2. Lỗi Domain Boundary giữa Ngân hàng và Ví điện tử (HOLDOUT_06)
- **Vị trí**: [context_builder.py](file:///c:/Users/Bien/Desktop/Zalo Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/context_builder.py#L46-L73)
- **Hiện tượng**: User yêu cầu "Kiểm tra số dư tài khoản ngân hàng của tôi còn bao nhiêu". Cả Model A và Model B đều gọi `ewallet.get_balance` thay vì `banking.get_balance`.
- **Nguyên nhân cốt lõi**:
  Trong `keywords_domain_map` của `context_builder.py`:
  - Từ khóa `"ngân hàng"` và `"tài khoản"` bị gán vào domain `"ewallet"`, trong khi `"banking"` hoàn toàn không có trong map.
  - Khi `ContextBuilder.filter_tool_schemas` chạy trên sample `train_0005` (có 43 tools), từ `"ngân hàng"` kích hoạt lọc domain `"ewallet"`. Kết quả là danh sách tools gửi cho LLM chỉ có: `ewallet.get_balance`, `ewallet.transfer`, `ewallet.topup_mobile`, `ewallet.pay_qr`, `sys.ask_missing_info`.
  - **Tool `banking.get_balance` đã bị lọc mất khỏi prompt trước khi LLM kịp nhìn thấy!** Model buộc phải chọn tool duy nhất có thể đọc số dư là `ewallet.get_balance`.
- **Khắc phục**:
  Tách bạch rõ ranh giới ngữ nghĩa giữa `banking` ("ngân hàng", "stk", "tài khoản ngân hàng", "tiết kiệm") và `ewallet` ("ví", "ví điện tử", "momo", "zalopay", "nạp thẻ"). Đồng thời bổ sung domain `banking` vào mapping.

---

### 2.3. Lỗi Slot Binding & Entity Grounding (HOLDOUT_03)
- **Vị trí**: [action_safety_policy.py](file:///c:/Users/Bien/Desktop/Zalo Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/action_safety_policy.py#L215-L259) và System Prompt
- **Hiện tượng**: User yêu cầu "Bật quạt phòng làm việc số 3 đi". Model hiểu nhầm `số 3` (tốc độ quạt / speed) thành `device_id="3"` hoặc không phân giải được `device_id="fan_office"`.
- **Nguyên nhân cốt lõi**:
  - LLM gán nhầm token số `3` vào trường định danh `device_id` thay vì trường `speed`. Khi gửi `device_id="3"` vào hệ thống, `ToolEnv` báo lỗi `không tìm thấy device_id='3'`.
  - Hệ sinh thái chưa có module chuẩn hóa slot kiểu dữ liệu (Typed Slot Normalizer) để tách biệt số chỉ mức độ (`số 3` -> `speed=3`) và tên phòng/thiết bị (`phòng làm việc` -> `fan_office`).
- **Khắc phục**:
  1. Triển khai `VietnameseArgumentNormalizer` giải quyết typed slot binding: chuẩn hóa quạt `số 1/2/3` thành `speed: int`, điều hòa nhiệt độ thành `temperature: float`, phòng thành `device_id: <type>_<room>`.
  2. Thêm rule trong prompt và resolver hướng dẫn phân tách định danh thiết bị và mức độ điều khiển.

---

### 2.4. Lỗi Multi-step & Premature Stop (HOLDOUT_11)
- **Vị trí**: [controller.py](file:///c:/Users/Bien/Desktop/Zalo Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/controller.py#L240-L248)
- **Hiện tượng**: User yêu cầu "Tìm số điện thoại của Lan trong danh bạ và gọi cho Lan". Model gọi `contacts.search(query='Lan')`. Sau khi nhận kết quả đọc, Model dừng lại hoặc trả về văn bản, không gọi tiếp `phone.call`.
- **Nguyên nhân cốt lõi**:
  - Model không duy trì `TaskPlanner` (kế hoạch thực thi tác vụ đa bước). Sau khi thực thi xong bước 1 (READ), model sinh văn bản thông báo hoặc bị controller coi là `UNRESOLVED` do vướng logic kiểm tra câu ghép.
  - Không có cơ chế state tracking để ép buộc pipeline chuyển tiếp từ tool READ sang tool ACTION phụ thuộc khi đã có kết quả đầu ra.
- **Khắc phục**:
  Thêm `TaskPlanner` dạng DAG/State Machine: phân rã intent thành subtasks (`contacts.search` -> `phone.call`). Sau khi READ có kết quả, tự động trích xuất phone number từ tool result và tiếp tục lập kế hoạch cho `phone.call`.

---

### 2.5. Lỗi Tool Loop (HOLDOUT_07)
- **Vị trí**: [controller.py](file:///c:/Users/Bien/Desktop/Zalo Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/controller.py#L286-L296)
- **Hiện tượng**: Qwen3-4B gọi `smart_home.get_status` lặp lại 4 lần liên tiếp cho đến khi chạm `MAX_STEPS_REACHED`.
- **Nguyên nhân cốt lõi**:
  - Qwen3 sau khi nhận kết quả quan sát (read result) lại tiếp tục suy luận và phát lại cùng lệnh đọc mà không nhận thức rằng tác vụ đọc đã hoàn tất.
  - Dù controller có kiểm tra `consecutive_duplicate_actions`, ngưỡng giới hạn cho phép lặp lại nhiều lần hoặc logic reset chưa chặt chẽ với tool READ. Với tool READ nếu cùng tham số và đã có kết quả hợp lệ, bắt buộc phải FINISH ngay nếu không có hành động ghi phụ thuộc.
- **Khắc phục**:
  Chặn ngay việc gọi lại cùng 1 tool READ với cùng tham số nếu đã nhận được kết quả thành công và không có subtask nào khác. Tự động chuyển thành `FINISH`.

---

### 2.6. Lỗi Timeout và Latency > 30s
- **Vị trí**: [eval_holdout_runner.py](file:///c:/Users/Bien/Desktop/Zalo Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/evaluation/holdout/eval_holdout_runner.py#L306) và [local_backend.py](file:///c:/Users/Bien/Desktop/Zalo Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/llm/local_backend.py#L103-L114)
- **Hiện tượng**: Qwen3-4B có 3 ca latency > 30s (tối đa 38.61s) nhưng report vẫn ghi `timeout_rate: 0.0`.
- **Nguyên nhân cốt lõi**:
  1. Runner gán cứng `"timeout_rate": 0.0` thay vì tính tỷ lệ các sample có `latency > 30.0` hoặc `status == "TIMEOUT"`.
  2. Model Qwen3-4B có kích thước 4B parameters, sinh token chậm hơn nhiều so với 1.5B trên GPU RTX 2050 (4GB VRAM) và dễ bị phình KV-cache khi multi-step.
- **Khắc phục**:
  1. Sửa evaluator: `timeout_rate = sum(1 for r in results if r["latency"] > 30.0 or r["status"] == "TIMEOUT") / total`.
  2. Tối ưu hoá prompt token size, eager loading warmup, cắt bớt tool schema không cần thiết.

---

### 2.7. Lỗi Metadata trong Report
- **Vị trí**: [eval_holdout_runner.py](file:///c:/Users/Bien/Desktop/Zalo Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/evaluation/holdout/eval_holdout_runner.py#L282)
- **Hiện tượng**: Runner hardcode `"model": "Qwen2.5-1.5B-Instruct"` trong output json summary, khiến report của Model B (Qwen3-4B) hiển thị sai tên model.
- **Khắc phục**: Tự động trích xuất tên model từ `model_path` hoặc `config`.

---

## 3. QUYẾT ĐỊNH: REFACTOR HAY REBUILD?

### Quyết định: **REFACTOR KIẾN TRÚC MỞ RỘNG (MODULAR REFACTOR)**
Không rebuild lại toàn bộ từ con số 0, vì:
1. **P0 Contract và Gateway Adapter đang hoạt động rất tốt**: 21 tests P0 và 172 tests P1 đã pass. Giao diện `ZAICToolGateway` chuẩn và cách ly hoàn toàn môi trường.
2. **Controller và ActionParser đã có khung sườn đa bước vững chắc**: Đã có `AgentController`, `ActionParser`, `ActionSafetyPolicy`, `SchemaValidator`.
3. **Các lỗi phát hiện đều có nguyên nhân cô lập rõ ràng**: Lỗi evaluator, lỗi domain mapping trong `ContextBuilder`, thiếu `TaskPlanner` trạng thái cho READ->WRITE, thiếu `VietnameseArgumentNormalizer`, và thiếu loop breaking cho tool READ.

### Kế hoạch Refactor (Phase B):
1. **Evaluator & Metrics Fix**:
   - Cập nhật công thức official competition score theo đúng `docs/evaluation.md`.
   - Sửa điều kiện đánh giá `REFUSAL`/`negation` chấp nhận `AgentStatus.STOPPED`.
   - Sửa tính `timeout_rate` chính xác.
   - Sửa dynamic model name từ config.
2. **ContextBuilder & Domain Routing**:
   - Thêm domain `banking` và phân tách hoàn toàn với `ewallet`.
   - Tối ưu hóa semantic filtering.
3. **VietnameseArgumentNormalizer**:
   - Module chuẩn hóa tiếng Việt cho datetime (ngày mai, hôm nay, giờ sáng/chiều), số tiền (nghìn, triệu), tốc độ quạt (số 1, 2, 3 -> speed: int), nhiệt độ điều hòa (độ C).
4. **TaskPlanner & Loop Breaker**:
   - Tích hợp vào Controller: ngăn chặn lặp tool READ nếu đã có kết quả.
   - Hỗ trợ pipeline READ -> WRITE tự động truyền tham số (như tìm kiếm danh bạ lấy sđt để gọi).
5. **Prompting & Schema Alignment**:
   - Cập nhật prompt chỉ dẫn rõ ràng cho typed slots và domain boundaries.

