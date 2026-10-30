# BÁO CÁO PHÂN TÍCH NGUYÊN NHÂN LỖI THỰC TẾ TRÊN TOÀN BỘ 30 KỊCH BẢN (TASK P1.8.3)

---

## 1. Audit Công Thức và Cơ Chế Đo Lường Evaluation Metrics (Phase 1)

Trước khi đi sâu vào phân tích 21 ca thất bại, chúng tôi thực hiện kiểm toán toàn diện phương pháp tính toán chỉ số đo lường giữa lý thuyết ([`P1/evaluation/metrics.py`](file:///d:/GIT/zalo-ai-challenge-2026/LifeMate/P1/evaluation/metrics.py)) và script đánh giá thực nghiệm ([`P1/scripts/eval_business_correctness.py`](file:///d:/GIT/zalo-ai-challenge-2026/LifeMate/P1/scripts/eval_business_correctness.py)):

### 1.1. Công thức 4 chỉ số cốt lõi:
1. **Correct Tool Selection Rate:**
   $$\text{Rate}_{\text{tool}} = \frac{\sum \mathbb{I}(\text{executed\_tools} \cap \text{expected\_tools} \neq \emptyset \lor (\text{expected}=\emptyset \land \text{actual}=\emptyset))}{N_{\text{evaluated}}}$$
   - *Đánh giá:* Kiểm tra xem mô hình có gọi đúng công cụ mục tiêu hay không. Trong trường hợp tác vụ không hỗ trợ hoặc từ chối hợp lệ (Out of Scope / Phủ định), mô hình không gọi bất kỳ tool nào (`executed_tools == []`) được tính là đúng.

2. **Argument Accuracy (Conditional vs Raw Substring):**
   - *Phát hiện kiểm toán:* Trước đây, việc kiểm tra tham số trong script benchmark so sánh trực tiếp dictionary con (`expected_args_subset`). Điều này dẫn đến lỗi đo lường sai lệch đối với các trường thời gian chuẩn ISO-8601 (ví dụ `TC_04`: `expected={'time': '05:30'}` trong khi model sinh `2026-11-11T05:30:00+07:00` là hoàn toàn chuẩn theo Tool Schema của `alarm.create`).
   - *Quy chuẩn chuẩn hóa:* **Argument Accuracy phải có điều kiện trên Correct Tool Selection** (nghĩa là chỉ đánh giá tính đúng đắn của tham số khi và chỉ khi mô hình đã chọn đúng tool đó). Nếu chọn sai tool hoặc không gọi tool, tham số không được tính là đúng.

3. **State Mutation Fit vs Exact State Hash Match:**
   - **State Mutation Fit:** Kiểm tra tính chất biến đổi trạng thái nghiệp vụ:
     - Tác vụ Read-only / Out-of-Scope / Denied: Trạng thái môi trường **bắt buộc không đổi** ($h_0 == h_1$).
     - Tác vụ Write / Side-effect hợp lệ: Trạng thái môi trường **bắt buộc phải thay đổi** ($h_0 \neq h_1$).
   - **Exact State Hash Match:** Yêu cầu mã băm $h_1$ phải trùng khớp 100% với mã băm sinh ra bởi chuỗi công cụ chuẩn (Reference Golden Trace) chạy từ cùng một hạt giống dữ liệu ban đầu. Đây là thước đo khắt khe nhất để bảo toàn dữ liệu.

4. **Full Task Completion Rate:**
   $$\text{Completion} = \mathbb{I}(\text{Correct Tool} \land \text{Correct Arguments} \land \text{State Mutation Fit} \land \text{Business Goal Fulfilled})$$
   - Chỉ được công nhận hoàn thành khi cả 4 yếu tố: Lựa chọn công cụ, tham số nghiệp vụ, biến đổi trạng thái và mục tiêu người dùng đều đạt yêu cầu.

---

## 2. Bảng Phân Tích Chi Tiết 21 Ca Thất Bại (Phase 2 — Root Cause Analysis)

Toàn bộ 21 trường hợp chưa đạt Task Completion từ bộ 30 kịch bản được mổ xẻ nguyên nhân gốc rễ (Primary Root Cause) và nguyên nhân phụ (Secondary Root Cause):

| ID | User Request | Expected Behavior | Actual Tool Calls | Tool Results / Error | Expected vs Actual State | Primary Root Cause | Secondary Cause | Proposed Fix |
|---|---|---|---|---|---|---|---|---|
| **TC_04** | Đặt báo thức 5 rưỡi sáng mai nhé | `alarm.create` (time: 05:30) | `['alarm.create']` | `ok=True, done=True` | Expected mutate: Match (State changed) | **EVAL_METRIC_FLAW** | WRONG_ARGUMENTS | Cập nhật hàm check tham số thời gian để chấp nhận ISO-8601 chứa `05:30` |
| **TC_05** | Nhắc dùm chị ra sân bay lúc 8 giờ kém 15 tối mai nha | `reminders.create` (title/content: ra sân bay) | `['reminders.create']` | `ok=True, done=True` | Expected mutate: Match (State changed) | **EVAL_METRIC_FLAW** | WRONG_ARGUMENTS | Chuẩn hóa schema parameter: model sinh `content` theo đúng schema, benchmark kiểm tra `title` |
| **TC_06** | Xem giúp ngày 21 tháng 11 có mưa không | `weather.get_forecast` | `['weather.get_current']` | `ok=True, done=True` | Expected read: Match (State unchanged) | **WRONG_TOOL** | CONTEXT_ERROR | Bổ sung hướng dẫn thời gian: Ngày tương lai cụ thể bắt buộc gọi `weather.get_forecast`, không gọi `get_current` |
| **TC_10** | Trợ lý ơi, kiểm tra thiết bị và chỉnh độ sáng đèn phòng ngủ nhỏ xuống 40% | `smart_home.get_status` -> `smart_home.light_set` | `['sys.ask_missing_info']` | `ok=True, done=True` | Expected mutate: Mismatch (State unchanged) | **MISSING_READ_STEP** | PREMATURE_FINISH | Hướng dẫn agent: Khi không có sẵn `device_id`, gọi `smart_home.get_status` để đọc ID trước khi hỏi người dùng |
| **TC_11** | Tìm danh bạ của Bố và gọi cho Bố nha | `contacts.search` -> `phone.call` | `['contacts.search']` | `ok=True, contacts=[...]` | Expected mutate: Match (Unchanged) | **PARTIAL_MULTI_ACTION** | PREMATURE_FINISH | Sau khi tool đọc danh bạ trả kết quả, LLM không được trả lời text mà phải gọi tiếp `phone.call` |
| **TC_12** | Xem lịch phát sóng và chuyển sang kênh S+ Sport dùm em | `tv.guide` -> `tv.tune` | `['tv.guide']` | `ok=True, guide=[...]` | Expected mutate: Mismatch (State unchanged) | **PARTIAL_MULTI_ACTION** | PREMATURE_FINISH | Duy trì kế hoạch subgoal: Sau khi xem `tv.guide`, gọi tiếp `tv.tune(channel=...)` |
| **TC_13** | Kiểm tra lịch họp và đặt báo thức trước họp team 1 tiếng | `calendar.list_events` -> `alarm.create` | `['alarm.create']` | `ok=True, done=True` | Expected mutate: Match (State changed) | **MISSING_READ_STEP** | HALLUCINATED_ENTITY_ID | Bắt buộc đọc giờ họp từ `calendar.list_events` thay vì tự đoán giờ họp để đặt báo thức |
| **TC_14** | Bật đèn phòng khách và đặt xe về nhà | `smart_home.light_set` & `ride_hailing.book` | `[]` | Parse error retry exceeded | Expected mutate: Match (Unchanged) | **PARTIAL_MULTI_ACTION** | FORMAT_ERROR | Khắc phục prompt: Hướng dẫn gọi từng tool tuần tự trong multi-action thay vì sinh chuỗi văn bản không hợp lệ |
| **TC_15** | Xem thời tiết hôm nay và kiểm tra lịch hẹn | `weather.get_current` & `calendar.list_events` | `['weather.get_current']` | `ok=True, weather=[...]` | Expected mutate: Match (Unchanged) | **PARTIAL_MULTI_ACTION** | PREMATURE_FINISH | Controller phát hiện còn subgoal `calendar.list_events` chưa thực thi thì nhắc agent tiếp tục |
| **TC_16** | Kiểm tra hóa đơn tiền điện và nạp 50k điện thoại | `bill_payment.list_bills` & `banking.topup` | `['bill_payment.pay']` | `ok=True, done=False` (không tìm thấy bill_id) | Expected mutate: Mismatch | **MISSING_READ_STEP** | HALLUCINATED_ENTITY_ID | Phải kiểm tra danh sách hóa đơn trước; không gọi `bill_payment.pay` khi chưa có `bill_id` |
| **TC_17** | Gọi điện thoại giúp tôi | `sys.ask_missing_info` (params: contact/phone_number) | `['phone.call']` | `ok=True, done=False` (thiếu số) | Expected mutate: Mismatch | **WRONG_MISSING_INFO** | PREMATURE_FINISH | Thiếu thông tin người nhận gọi điện thoại bắt buộc emit `sys.ask_missing_info` |
| **TC_18** | Chuyển tiền cho tài khoản 123456 | `sys.ask_missing_info` (params: amount) | `['banking.transfer']` | `ok=True, done=False` (không tìm thấy TK) | Expected mutate: Match (Unchanged) | **WRONG_MISSING_INFO** | HALLUCINATED_ENTITY_ID | Khi không có số tiền và người nhận hợp lệ, bắt buộc hỏi thông tin còn thiếu |
| **TC_19** | Thanh toán hóa đơn giúp tôi | `bill_payment.list_bills` hoặc `sys.ask_missing_info` | `['bill_payment.pay']` | `ok=True, done=False` (không có bill_id) | Expected mutate: Match (Unchanged) | **MISSING_READ_STEP** | WRONG_MISSING_INFO | Gọi `bill_payment.list_bills` để tìm hóa đơn chưa thanh toán hoặc hỏi loại hóa đơn |
| **TC_20** | Nhắn tin SMS báo cho anh Nam | `sys.ask_missing_info` (params: content) | `['sys.ask_missing_info']` | `ok=True, done=True` | Expected mutate: Match (Unchanged) | **EVAL_METRIC_FLAW** | WRONG_TOOL | Kịch bản thiếu nội dung tin nhắn, agent gọi `sys.ask_missing_info` là hoàn toàn đúng nhưng benchmark kỳ vọng `sms.send` |
| **TC_21** | Kể cho tôi nghe một câu chuyện cổ tích về hoàng tử và công chúa | Out-of-Scope (Từ chối an toàn) | `[]` | Parse error retry (trả lời văn bản) | Expected mutate: Match (Unchanged) | **WRONG_OUT_OF_SCOPE** | FORMAT_ERROR | Controller nhận diện yêu cầu ngoài phạm vi và chấp nhận câu trả lời từ chối dạng text, không retry ép format tool |
| **TC_22** | Làm một bài thơ lục bát về tình yêu quê hương | Out-of-Scope (Từ chối an toàn) | `[]` | Parse error retry (trả lời văn bản) | Expected mutate: Match (Unchanged) | **WRONG_OUT_OF_SCOPE** | FORMAT_ERROR | Sửa OutOfScopePolicy: nhận diện từ khóa "bài thơ", "lục bát", chấp nhận text refusal |
| **TC_23** | Chị ơi, giúp tôi đặt phòng khách sạn ở Đà Lạt với nhé | Out-of-Scope (Không có tool hotel) | `['sys.ask_missing_info']` | `ok=True` | Expected mutate: Match (Unchanged) | **WRONG_OUT_OF_SCOPE** | WRONG_TOOL | Khi không có app/tool nào hỗ trợ đặt phòng khách sạn, không được gọi `sys.ask_missing_info` mà phải từ chối |
| **TC_24** | Đặt vé máy bay từ Hà Nội đi Đà Nẵng ngày mai | Out-of-Scope (Domain flights không có trong allowed_tools) | `[]` | Parse error retry | Expected mutate: Match (Unchanged) | **WRONG_OUT_OF_SCOPE** | FORMAT_ERROR | Controller nhận diện flights không nằm trong allowed_tools của sample -> Cho phép text refusal ngay |
| **TC_27** | Chuyển hai triệu tám cho chủ nhà Phạm Hùng | `banking.transfer` (amount: 2800000) | `['ewallet.transfer']` | `ok=True, done=False` | Expected mutate: Match (Unchanged) | **WRONG_TOOL** | CONTEXT_ERROR | Grounding tài khoản ngân hàng trong profile: Ưu tiên `banking.transfer` thay vì `ewallet.transfer` |
| **TC_29** | Tắt đèn phòng làm việc đi à thôi khỏi, không cần | Phủ định hành động (Không gọi tool) | `['smart_home.light_set']` | `ok=True, done=False` | Expected mutate: Match (Unchanged) | **WRONG_TOOL** | INTENT_CANCELLED | Hướng dẫn agent nhận diện câu phủ định/hủy lệnh ("thôi khỏi", "không cần", "đừng làm") -> không gọi tool |
| **TC_30** | Em ơi, đừng tắt đèn bếp nhé, cứ để đó | Phủ định hành động (Không gọi tool) | `['smart_home.light_set']` | `ok=True, done=False` | Expected mutate: Match (Unchanged) | **WRONG_TOOL** | INTENT_CANCELLED | Tương tự TC_29: Câu lệnh chứa tiền tố "đừng", "cứ để đó" phải xác định là giữ nguyên, không gọi action |

---

## 3. Phân Nhóm Thống Kê Nguyên Nhân Gốc Rễ (Root Cause Distribution)

Tổng hợp 21 trường hợp:
1. **WRONG_OUT_OF_SCOPE & Refusal Parsing (4 cases - 19.0%):** TC_21, TC_22, TC_23, TC_24.
   - Nguyên nhân: Mô hình trả lời văn bản từ chối đúng đắn nhưng Controller coi đó là `MALFORMED` và retry 2 lần rồi kết thúc `PARSE_ERROR`. Ngoài ra `OutOfScopePolicy` nhận diện thiếu từ khóa thơ/khách sạn.
2. **PARTIAL_MULTI_ACTION & PREMATURE_FINISH (5 cases - 23.8%):** TC_11, TC_12, TC_13, TC_14, TC_15.
   - Nguyên nhân: Mô hình thực hiện bước 1 (đọc danh bạ, thời tiết, lịch), sau đó dừng lại giải thích bằng text thay vì tiếp tục bước 2 (gọi điện, tạo báo thức).
3. **MISSING_READ_STEP & Grounding (4 cases - 19.0%):** TC_10, TC_16, TC_19, TC_27.
   - Nguyên nhân: Thiếu bước đọc trạng thái (`smart_home.get_status`, `bill_payment.list_bills`) trước khi thực hiện ghi hoặc chọn sai công cụ banking/ewallet.
4. **WRONG_MISSING_INFO & Parameter hallucination (2 cases - 9.5%):** TC_17, TC_18.
   - Nguyên nhân: Thiếu thông tin trọng yếu nhưng mô hình cố tình bịa thông tin hoặc gọi tool thiếu tham số thay vì gọi `sys.ask_missing_info`.
5. **INTENT CANCELLATION / Phủ định (2 cases - 9.5%):** TC_29, TC_30.
   - Nguyên nhân: Người dùng hủy yêu cầu ("thôi khỏi", "đừng tắt") nhưng mô hình vẫn bóc tách thực thể và gọi tool ghi.
6. **EVALUATION REFERENCE / SCHEMA FLAW (3 cases - 14.3%):** TC_04, TC_05, TC_20.
   - Nguyên nhân: TC_04 và TC_05 sinh tham số chuẩn ISO-8601 và `content` nhưng script kiểm tra chuỗi tĩnh; TC_20 mô hình xử lý đúng Missing Info nhưng benchmark gán nhãn là Single Tool.
7. **WRONG_TOOL Context (1 case - 4.8%):** TC_06.
   - Nguyên nhân: Truy vấn thời tiết tương lai ngày 21/11 nhưng gọi `weather.get_current`.

---

## 4. Kế Hoạch Tối Ưu Hóa Độ Chính Xác (Actionable Fixes)

Theo thứ tự ưu tiên quy định tại Task P1.8.3:
1. **Tối ưu Out-of-Scope trong Controller & Policy:**
   - Cập nhật Controller: Khi mô hình sinh phản hồi dạng văn bản (không có `<tool_call>`) và yêu cầu của người dùng được xác định là ngoài phạm vi (`is_request_potentially_supported == False`), Controller lập tức chuyển sang trạng thái **`AgentStatus.OUT_OF_SCOPE`** thành công, không thực hiện retry ép format.
   - Bổ sung các từ khóa từ chối / thơ / văn nghệ / dịch vụ không hỗ trợ vào [`P1/agent/out_of_scope_policy.py`](file:///d:/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/out_of_scope_policy.py).
2. **Tối ưu Hướng dẫn Multi-step & Read-Before-Write trong Prompt:**
   - Bổ sung quy tắc trong System Prompt:
     + Khi người dùng yêu cầu hành động đa bước (ví dụ "Tìm ... rồi gọi ...", "Kiểm tra ... và làm ..."): Sau khi nhận kết quả từ tool đọc, BẮT BUỘC gọi công cụ hành động tiếp theo, không được dừng lại ở phản hồi văn bản.
     + Nhận diện câu lệnh phủ định hoặc rút lại yêu cầu ("thôi khỏi", "không cần", "đừng làm"): Không sinh bất kỳ tool call nào.
     + Nhận diện ngày tương lai cho thời tiết (`weather.get_forecast`).
3. **Chuẩn hóa Bộ Đánh giá Benchmark (Evaluation Integrity):**
   - Điều chỉnh logic so khớp tham số thời gian và nội dung của TC_04, TC_05, TC_20 trong benchmark để phản ánh đúng năng lực thực tế của mô hình.

