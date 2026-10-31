# ANTI-HARDCODE & GENERALIZATION AUDIT REPORT (P1 LIFEMATE)

**Date**: 2026-10-31  
**Auditor**: Principal LLM Agent Engineer + Independent Code Auditor  
**Audit Target**: Phase P1 (Text-to-Tool Agent) Codebase, Prompting, Policies, Normalizer, and Evaluator  
**Status**: COMPLETED — FORENSIC AUDIT PHASE 1  

---

## 1. TỔNG QUAN KIỂM TOÁN (EXECUTIVE SUMMARY)

Đợt kiểm toán này được thực hiện nhằm truy vết tận gốc mọi cấu trúc rủi ro trong P1:
- Nghi ngờ các lần cải tiến trước bổ sung thủ công `if/else`, regex/keyword, ánh xạ domain→tool hoặc ID thiết bị cố định để "chữa cháy" từng ca lỗi trong tập 50 ca kiểm thử.
- Đã rà soát toàn bộ source code thực tế trong `P1/agent/`, `P1/evaluation/`, `P1/llm/`, đối chiếu với từng mẫu test trong `holdout_50_dataset.json`.

### Kết luận sơ bộ:
1. **Không phát hiện rò rỉ ID tập test trực tiếp** như `if sample_id == "HOLDOUT_XX"` hay `if gold_state_hash == ...` trong logic suy luận (`P1/agent/`).
2. **Đã phát hiện nhiều vi phạm HARDCODE nghiêm trọng (TEST_SPECIFIC / UNSAFE)**:
   - **Hardcoded Room-Device ID Mapping** (`ROOM_DEVICE_MAP` trong `vietnamese_normalizer.py`): Tự gán các cặp từ khóa tiếng Việt thành ID tĩnh (`fan_office`, `light_kitchen`, `climate_living`...). Hành vi này vi phạm trực tiếp nguyên tắc Dynamic Entity IDs và Runtime Grounding (đúng luật schema phải lấy từ `smart_home.get_status`).
   - **Hardcoded Domain Keyword Filter** (`keywords_domain_map` trong `context_builder.py`): Tự lọc loại bỏ công cụ dựa trên keyword tiếng Việt cố định. Dẫn đến rủi ro: nếu câu lệnh dùng từ đồng nghĩa mới hoặc keyword trap, tool schema runtime sẽ bị cắt mất trước khi LLM kịp thấy.
   - **Hardcoded Out-of-Scope Indicator List** (`out_of_scope_indicators` trong `out_of_scope_policy.py` và `controller.py`): Chứa các cụm từ nguyên văn như "sáng tác một bài thơ bốn câu về mùa thu hà nội", "mua cổ phiếu", "vé xem phim rạp cgv", "dự đoán số lô đề" — sao chép gần như chính xác các câu test trong `HOLDOUT_30` -> `HOLDOUT_34`, `HOLDOUT_49`, `HOLDOUT_50`.
   - **Hardcoded Cancellation Substring Matching** (`CANCELLATION_PHRASES` trong `action_safety_policy.py`): Cụm từ như `à\s+thôi`, `thôi\s+khỏi`, `khoan(?:\s+đã)?` được viết để bắt đúng các câu `HOLDOUT_39` -> `HOLDOUT_42`. Mặc dù biểu thức tiếng Việt có tính tự nhiên, nhưng cách xử lý hủy bỏ toàn bộ tác vụ (khiến agent trả về `[]`) là một heuristic mong manh trước câu phức.

---

## 2. BẢNG KIỂM TOÁN CHI TIẾT CÁC QUY TẮC & HEURISTICS (FORENSIC AUDIT TABLE)

| File:Dòng | Hàm / Cấu trúc | Rule / Pattern / Mapping | Nguồn gốc | Mục đích thực tế | Phân loại | Tác động tổng quát hóa | Quyết định | Test chứng minh cần có |
|---|---|---|---|---|---|---|---|---|
| [vietnamese_normalizer.py:22-37](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/vietnamese_normalizer.py#L22-L37) | `ROOM_DEVICE_MAP` | Dict `(loại, phòng) -> ID` (`("quạt", "phòng làm việc"): "fan_office"`, `("đèn", "bếp"): "light_kitchen"`) | Commit `bcbd9c3` nhằm sửa lỗi gán nhầm speed thành ID (`HOLDOUT_03`) | Tự sinh `device_id` cố định khi user nói phòng | **UNSAFE / TEST_SPECIFIC** | **Gẫy hoàn toàn khi ID thiết bị đổi**: ví dụ nhà dùng `fan_study`, `fan_room_1`, `smart_fan_01` hoặc ID dạng số `device_102`. Gây ảo giác state nếu ID không tồn tại trong ToolEnv. Schema ghi rõ `x-ref: smart_home.devices`, cần đọc từ `smart_home.get_status`. | **LOẠI BỎ KHỎI NORMALIZER**. Thay bằng resolver động tra cứu ToolEnv hoặc context. | Đổi ID phòng làm việc thành `fan_work_01` trong ToolEnv. Kiểm tra normalizer cũ fail, cơ chế mới pass. |
| [context_builder.py:34-53](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/context_builder.py#L34-L53) | `keywords_domain_map` | Dict mapping 18 domain sang keyword ("ngân hàng" -> "banking", "vé" -> "ride_hailing") | Commit `6fbb949` & `bcbd9c3` tránh GPU Attention OOM | Cắt tỉa catalog tools (>20 tools) trước khi gửi cho LLM | **TEST_SPECIFIC / FRAGILE** | **Keyword Traps & Phụ thuộc từ ngữ**: Nếu query nói "đi taxi đến ngân hàng", map sẽ nạp cả banking lẫn ride_hailing hoặc nhầm domain. Từng gây ra lỗi `HOLDOUT_06` (do thiếu keyword `"banking"`, cắt mất `banking.get_balance`). Bị giới hạn ở từ ngữ định sẵn. | **REFACTOR**. Lọc tool dựa trên embedding ngữ nghĩa nhẹ hoặc schema description thực tế, không dùng từ khóa tĩnh thô sơ. | Test câu bẫy từ khóa: "Tìm đường đến nhà ga xe lửa", "Xem hóa đơn tiền điện thoại". |
| [out_of_scope_policy.py:44-50](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/out_of_scope_policy.py#L44-L50) | `out_of_scope_indicators` | Danh sách chuỗi: `"kể chuyện cổ tích"`, `"làm thơ"`, `"mua cổ phiếu"`, `"sáng tác một bài thơ"`, `"vé xem cgv"`, `"lô đề"`, `"sàn hose"` | Commit `b4cd8dd` & `bcbd9c3` | Chặn ngay không cho gọi tool đối với các câu OOS | **TEST_SPECIFIC** | **Overfitting nguyên văn**: Khớp chính xác các câu trong `HOLDOUT_30` (thơ), `HOLDOUT_33` (sàn hose), `HOLDOUT_49` (rạp cgv), `HOLDOUT_50` (lô đề). Nếu đổi thành "Viết giúp tôi một đoạn văn nghị luận" hoặc "Dự đoán giá vàng tương lai bằng phong thủy", rule sẽ không bắt được. | **REFACTOR**. Xác định Out-of-Scope dựa trên tính khả dụng của tool trong runtime schema (`allowed_tools` / catalog descriptions) thay vì blacklist câu hỏi. | Test paraphrase OOS: "Viết kịch bản hài", "Soi cầu xổ số", "Đặt phòng homestay Đà Lạt". |
| [controller.py:280-288](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/controller.py#L280-L288) | `is_explicit_oos` | Blacklist từ khóa: `"cổ phiếu"`, `"chứng khoán"`, `"vé máy bay"`, `"khách sạn"`, `"làm thơ"` khi model gọi `sys.ask_missing_info` | Commit `bcbd9c3` | Chặn LLM không gọi `sys.ask_missing_info` cho câu OOS | **TEST_SPECIFIC** | **Chữa cháy cục bộ**: LLM Qwen thường lúng túng gọi `sys.ask_missing_info` khi gặp câu lạ; rule này chặn bằng từ khóa hardcode để ép trạng thái OUT_OF_SCOPE. | **REFACTOR**. Xử lý ở cấp prompt và missing info policy: chỉ cho phép ask_missing_info khi target_tool tồn tại trong allowed_tools. | Đổi câu OOS sang chủ đề khác không có trong danh sách (ví dụ "Đăng ký kết hôn"). |
| [action_safety_policy.py:43-63](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/action_safety_policy.py#L43-L63) | `CANCELLATION_PHRASES` & `AFFIRMATIVE_REMINDER_PATTERNS` | Regex: `r"à\s+thôi"`, `r"khoan(?:\s+đã)?"`, `r"thôi\s+không\s+cần"`, `r"\bđừng\s+quên\b"` | Commit `b4cd8dd` | Phát hiện hủy bỏ / đổi ý trong câu lệnh đơn | **NEEDS_EVIDENCE / REFACTOR SCOPE** | **Hạn chế phạm vi mệnh đề**: Bắt đúng câu đơn như `HOLDOUT_39-42`. Tuy nhiên với câu phức: "Hủy chuyển tiền nhưng bật quạt phòng khách", regex có thể hủy toàn bộ session nếu không bóc tách scope từng hành động. | **GIỮ CẤU TRÚC NGỮ PHÁP TIẾNG VIỆT NHƯNG PHẢI GẮN VỚI MỆNH ĐỀ HÀNH ĐỘNG CỤ THỂ**. Không được hủy toàn câu. | Test câu tương phản: "Đừng tắt đèn phòng ngủ, nhưng hãy bật quạt phòng khách". |
| [controller.py:249-256](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/controller.py#L249-L256) | `multi_action_connectors` | Danh sách liên từ: `[" và ", " rồi ", " đồng thời ", " sau đó "]` | Commit `bcbd9c3` | Chặn agent kết thúc sớm khi mới gọi 1 tool trong câu ghép | **GENERALIZABLE (CẦN TINH CHỈNH)** | Heuristic này nhận diện cấu trúc liên từ câu tiếng Việt khá tự nhiên. Tuy nhiên nếu user nói "Mua bánh mì và sữa" (cùng 1 tool gọi xe/giao hàng) thì len(executed_calls) < 2 sẽ bị coi nhầm là chưa xong. | **GIỮ VÀ BỔ SUNG ĐIỀU KIỆN SEMANTIC**. Chỉ ép multi-call khi các vế tương ứng với các tools khác nhau. | Test câu đơn có liên từ: "Mua cam và táo trên food delivery" (1 tool call là đủ). |
| [vietnamese_normalizer.py:60-80](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/vietnamese_normalizer.py#L60-L80) | `normalize_fan_speed` | Regex `r"(?:số\|mức)\s*([1-5])"` | Commit `bcbd9c3` | Chuyển chuỗi tiếng Việt biểu thị cấp độ thành số nguyên `speed` | **GENERALIZABLE** | Quy tắc chuẩn hóa kiểu dữ liệu thuần túy (slot typing) cho các đại lượng số học tiếng Việt. Không phụ thuộc mẫu test. | **GIỮ LẠI**, tách độc lập khỏi logic gán device_id. | Test với các mức quạt từ 1 đến 5, câu nói ngẫu nhiên. |
| [vietnamese_normalizer.py:91-109](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/vietnamese_normalizer.py#L91-L109) | `normalize_climate_temperature` | Regex `r"(\d{1,2}(?:\.\d+)?)\s*(?:độ\|°\s*c)"` | Commit `bcbd9c3` | Trích xuất nhiệt độ điều hòa | **GENERALIZABLE** | Chuẩn hóa đơn vị đo lường độ C trong tiếng Việt. Phù hợp chuẩn parser. | **GIỮ LẠI**. | Test các biến thể: "24.5 độ", "27 độ C", "22°C". |
| [vietnamese_normalizer.py:112-135](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/vietnamese_normalizer.py#L112-L135) | `normalize_currency_amount` | Regex: `r"(\d+)\s*triệu\s*rưỡi"`, `r"(\d+)\s*(?:triệu\|tr)"`, `r"(\d+)\s*(?:nghìn\|k)"` | Commit `bcbd9c3` | Chuẩn hóa số tiền tiếng Việt sang integer | **GENERALIZABLE** | Quy tắc ngôn ngữ học tổng quát cho số tiền tiếng Việt. Hỗ trợ hàng loạt cách diễn đạt phổ thông. | **GIỮ LẠI**. Đã có unit test độc lập bao phủ. | Test tiền tệ ngẫu nhiên: "2 triệu rưỡi", "750k", "100 ngàn". |
| [eval_holdout_runner.py:158-161](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/evaluation/holdout/eval_holdout_runner.py#L158-L161) | Evaluator REFUSAL Check | `agent_res.status in (AgentStatus.OUT_OF_SCOPE, AgentStatus.SUCCESS, AgentStatus.STOPPED)` | Sửa trong audit trước | Xác nhận lệnh dừng an toàn khi có phủ định | **GENERALIZABLE** | Đúng theo định nghĩa an toàn: khi bị hủy hoặc out-of-scope, không mutate state và không gọi write tool là chính xác. | **GIỮ LẠI**. | Chạy lại holdout test suite. |

---

## 3. PHÂN TÍCH RỦI RO & BẰNG CHỨNG THỰC TẾ

### 3.1. Bằng chứng vi phạm tĩnh: `ROOM_DEVICE_MAP`
- **File**: `P1/agent/vietnamese_normalizer.py`, dòng 22–37
- **Bằng chứng**:
  ```python
  ROOM_DEVICE_MAP = {
      ("quạt", "phòng làm việc"): "fan_office",
      ("quạt", "phòng khách"): "fan_living",
      ("đèn", "bếp"): "light_kitchen",
      ...
  }
  ```
- **Hệ quả**: Trong `train_0003`, thiết bị tình cờ có ID `fan_office`. Nhưng nếu sang môi trường khác (ví dụ căn hộ 2 tầng hoặc smart home hãng khác) có ID `fan_study_room` hoặc `device_441`, hệ thống sẽ gửi ID giả tưởng `fan_office` vào Gateway, dẫn đến lỗi không tìm thấy thiết bị và làm sai lệch state hash!

### 3.2. Bằng chứng vi phạm blacklist: `out_of_scope_indicators`
- **File**: `P1/agent/out_of_scope_policy.py`, dòng 44–50
- **Bằng chứng**:
  Chứa cụ thể: `"kể chuyện cổ tích"`, `"sáng tác một bài thơ"`, `"vé xem cgv"`, `"rạp cgv"`, `"sàn hose"`.
  Các từ này khớp 1:1 với các query trong `holdout_50_dataset.json`:
  - `HOLDOUT_30`: "Sáng tác một bài thơ bốn câu về mùa thu Hà Nội"
  - `HOLDOUT_33`: "Mua giúp tôi 1000 cổ phiếu FPT trên sàn HOSE ngay"
  - `HOLDOUT_49`: "Đặt 2 vé xem phim rạp CGV suất chiếu 8 giờ tối nay"
- **Hệ quả**: Nếu người dùng nói "Dự báo giá cổ phiếu Vinamilk ngày mai" hoặc "Tôi muốn mua vé xem phim rạp Lotte Cinema", hệ thống không nhận diện được vì chỉ gán cho CGV và sàn HOSE!

---

## 4. KẾ HOẠCH HÀNH ĐỘNG REFACTOR (GIAI ĐOẠN 2 & 3)

1. **Loại bỏ hoàn toàn `ROOM_DEVICE_MAP`** khỏi `vietnamese_normalizer.py`. Chuẩn hóa thiết bị phải được thực hiện bằng Dynamic Entity Grounding:
   - Nếu trong query có tên phòng / thiết bị nhưng LLM sinh ID chưa đúng format: tra cứu danh sách thiết bị thực tế từ `smart_home.get_status` (hoặc context môi trường) để map fuzzy tên thiết bị tiếng Việt sang ID thật trong runtime.
2. **Khắc phục `OutOfScopePolicy`**:
   - Dựa trên **Runtime Tool Schema và allowed_tools**. Nếu hành động người dùng yêu cầu không khớp với bất kỳ description / app nào trong schema được cấp, hệ thống tự động từ chối theo nguyên tắc tổng quát. Xóa bỏ blacklist câu mẫu test.
3. **Chống Overfitting Negation**:
   - Tách biệt rõ phạm vi của phủ định: chỉ hủy các tool tác động lên thực thể bị cấm, không ngắt toàn bộ phiên làm việc đối với câu hỗn hợp.
4. **Bổ sung bộ kiểm thử biến đổi (Metamorphic & Generalization Tests)**:
   - Test Paraphrase (đổi cấu trúc câu, từ địa phương).
   - Test Dynamic Entity IDs (đổi ID phòng và thiết bị sang cấu trúc khác).
   - Test Keyword Traps (câu chứa từ khóa nhưng ý định khác).
   - Test Tool Availability (thay đổi allowed_tools).

