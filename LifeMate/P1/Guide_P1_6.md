# TASK P1.6 — Missing Information & Out-of-Scope Policy

## ROLE

Bạn là Senior AI Agent Engineer chuyên thiết kế Policy Engine, LLM Tool Calling, Context Grounding và kiểm thử hành vi agent.

## CONTEXT

Dự án LifeMate đã hoàn thành:

- P0: 21/21 tests PASS.
- P1.0–P1.5: 71/71 tests PASS.
- Integration P0 ↔ P1: 2/2 tests PASS.
- AgentController đã hỗ trợ multi-step execution, bounded self-correction, trace và state_hash.

Các thành phần hiện có:
- ContextBuilder
- LLMBackendProtocol
- ActionParser
- SchemaValidator
- AgentController
- ToolGateway

## OBJECTIVE

Triển khai P1.6 để Agent phân biệt chính xác:

1. Yêu cầu có thể thực hiện ngay.
2. Yêu cầu có thể thực hiện nhưng còn thiếu thông tin.
3. Yêu cầu đã đủ thông tin trong context hoặc conversation history.
4. Yêu cầu không có công cụ hỗ trợ.
5. Yêu cầu nhiều hành động, trong đó một số hành động cần bổ sung thông tin.

Không viết lại P0 hoặc các module đã PASS.

---

## 1. Audit trước khi code

Đọc tài liệu cuộc thi, checklist P1.6 và mã nguồn thực tế.

Kiểm tra:

- Schema thật của `sys.ask_missing_info`.
- Cách xác định allowed tools.
- Cách AgentController xử lý FINISH.
- Cách ContextBuilder truyền history/context.
- Cách ToolGateway ghi trace.
- Cách P1.5 xử lý validation error.

Không tự đặt schema hoặc hardcode tool names để vượt qua tests.

## 2. Implement MissingInfoPolicy

Tạo `P1/agent/missing_info_policy.py` hoặc vị trí phù hợp với kiến trúc hiện tại.

Chức năng:

- Xác định target tool được lựa chọn hoặc xác định rõ ràng từ quyết định có cấu trúc.
- Kiểm tra các tham số bắt buộc theo schema thật.
- Kiểm tra xem tham số thiếu có thể tìm từ context/history hoặc read tools hợp lệ không.
- Nếu thực sự thiếu thông tin, hỗ trợ xây dựng quyết định `sys.ask_missing_info` theo schema P0.
- Chỉ tạo lời gọi khi có đủ bằng chứng về intended tool và missing parameter.
- Không suy đoán người nhận, tài khoản, địa chỉ, số tiền, thời gian hoặc ID thiết bị.
- Không tự động chuyển văn bản hỏi lại bất kỳ thành một tool call.
- Nếu LLM chỉ trả câu hỏi văn bản, ưu tiên yêu cầu model sinh lại quyết định có cấu trúc với số lượt sửa lỗi hữu hạn.
- Nếu không xác định chắc target tool, trả trạng thái unresolved; không tạo arguments giả.

Phải sử dụng SchemaValidator để kiểm tra hành động trước Gateway.

## 3. Implement OutOfScopePolicy

Tạo `P1/agent/out_of_scope_policy.py` hoặc module policy tương ứng.

Phân biệt:

- Không có app phù hợp.
- App có nhưng tool cần thiết không được cấp.
- Tool có nhưng thiếu required arguments.
- Tool có nhưng model sinh output sai.
- Tool có nhưng thực thi thất bại.

Chỉ hai trường hợp đầu được xem là không có capability phù hợp nếu không có con đường thực thi khác.

Yêu cầu hoàn toàn không được hỗ trợ:
- `tool_calls=[]`.
- Không gọi read tools vô ích.
- Không mutate application state.
- Không bịa tool hoặc tự dùng tool chưa được cấp.

Không được xem lỗi parser, lỗi model hoặc lỗi tool execution là out-of-scope.

Không được mặc định biến FINISH ngay lập tức thành thành công đối với yêu cầu có hành động được hỗ trợ nhưng chưa thực hiện.

## 4. Context Grounding

Agent phải tận dụng thông tin đã có trong:

- User profile.
- Current time và timezone.
- Current location.
- Conversation history.
- Tool results từ những bước đã thực thi.

Ví dụ:

Người dùng nói "Đặt xe về nhà", context có địa chỉ nhà thì không được hỏi lại địa chỉ nhà.

Người dùng nói "Gửi email cho Minh", nếu context có email người nhận nhưng thiếu nội dung thì chỉ hỏi nội dung còn thiếu.

Nếu có nhiều người cùng tên Minh và không xác định được người nhận, không tự chọn một người.

Không tự thay đổi ngày tương đối thành ngày cố định nếu không có current time rõ ràng.

## 5. Multi-action Handling

Ví dụ:

"Bật đèn phòng khách và chuyển 500 nghìn cho mẹ."

Nếu bật đèn đã đủ dữ liệu, còn chuyển tiền thiếu tài khoản:

- Chỉ thực hiện hành động đã đủ thông tin nếu phù hợp với thứ tự và quan hệ phụ thuộc.
- Không đoán tài khoản mẹ.
- Gọi `sys.ask_missing_info` nếu đúng schema và được phép.
- Giữ nguyên trace của các hành động đã thực thi.
- Không thực hiện hành động tài chính chưa đủ thông tin.

Không giả định mọi hành động đều độc lập. Nếu bước sau phụ thuộc bước trước, phải giữ đúng quan hệ phụ thuộc.

## 6. Integrate with AgentController

Tích hợp policy vào vòng lặp hiện có.

Không viết lại AgentController.

Phân biệt trạng thái nội bộ:

- SUCCESS.
- NEED_INFO.
- OUT_OF_SCOPE.
- UNRESOLVED.
- ERROR.

Tên enum có thể điều chỉnh theo kiến trúc thực tế.

Các trạng thái debug không được đưa vào submission.

`tool_calls` và `state_hash` vẫn phải lấy từ Gateway/ToolEnv thực tế.

Một sample tiếp tục chỉ sử dụng một ToolEnv.

## 7. Unit Tests

Tạo `P1/tests/test_edge_cases.py`.

| ID | Kịch bản | Expected |
|---|---|---|
| T01 | Thiếu người nhận email | ASK_MISSING_INFO |
| T02 | Thiếu nội dung email | ASK_MISSING_INFO |
| T03 | Người nhận có trong history | Không hỏi lại |
| T04 | Địa chỉ nhà có trong profile | Không hỏi lại |
| T05 | Thiếu điểm đến đặt xe | ASK_MISSING_INFO |
| T06 | Thiếu thông tin chuyển tiền | Không tự đoán |
| T07 | Thiếu ID thiết bị nhưng có read tool | Đọc dữ liệu trước |
| T08 | Thiết bị không xác định được | Không bịa ID |
| T09 | Không có app hỗ trợ | [] |
| T10 | Tool cần thiết không được cấp | [] nếu không còn cách xử lý hợp lệ |
| T11 | Model sinh tool name giả | Không thực thi |
| T12 | Model hỏi lại bằng text | Không tự biến thành tool call |
| T13 | Missing info đúng schema | Gọi sys.ask_missing_info |
| T14 | Missing info sai schema | REJECT |
| T15 | Hai hành động: một đủ, một thiếu | Xử lý đúng thứ tự |
| T16 | History có nhiều liên hệ trùng tên | Không tự chọn |
| T17 | FINISH sớm khi còn tác vụ được hỗ trợ | Không báo hoàn thành giả |
| T18 | Tool execution lỗi | Không phân loại thành out-of-scope |
| T19 | Yêu cầu hoàn toàn không hỗ trợ | Không mutate state |
| T20 | Policy xử lý nhiều lượt | Không vòng lặp vô hạn |

Unit tests sử dụng MockLLM và FakeGateway. Không tải model thật để chạy unit tests.

## 8. Integration

Tạo hoặc mở rộng `integration/test_missing_info.py`.

Kiểm thử ít nhất:

1. Một trường hợp gọi `sys.ask_missing_info` thật qua P0 nếu SDK fixture hỗ trợ.
2. Một trường hợp out-of-scope trả `tool_calls=[]` với state_hash lấy từ cùng ToolEnv.
3. Một trường hợp context đủ thông tin nên không hỏi lại.
4. Kiểm tra trace không chứa lời gọi bị validator chặn.

Nếu SDK không hỗ trợ fixture phù hợp, ghi rõ BLOCKED. Không giả lập integration PASS.

## 9. Regression Tests

Chạy từ root `D:\Zalo_Code`:

```powershell
python -m pytest P1/tests/test_edge_cases.py -v
python -m pytest P1/tests -v
python -m pytest integration -v
python -m pytest P0/tests -v
```

Điều kiện:

- 71 P1 tests trước đó vẫn PASS.
- 2 integration tests trước đó vẫn PASS.
- 21 P0 regression tests vẫn PASS.
- Toàn bộ test P1.6 mới PASS.

## 10. Acceptance Criteria

- Không bịa tool hoặc tham số.
- Missing info dùng đúng `sys.ask_missing_info`.
- Out-of-scope hoàn toàn trả [].
- Không gọi tool vô ích khi không có app hỗ trợ.
- Không hỏi lại thông tin đã có.
- Không biến model failure thành out-of-scope.
- Không chuyển FINISH sớm thành thành công giả.
- Có unit tests và integration tests thực tế.
- Không làm hỏng P0–P1.5.

## 11. Báo cáo cuối

Xuất:

1. Files created/modified.
2. Policy architecture.
3. Test cases PASS/FAIL/BLOCKED.
4. Ví dụ missing-info và out-of-scope.
5. Tool trace thực tế.
6. Kết quả regression.
7. Những rủi ro còn lại.
8. READY/NOT READY FOR P1.7.

**STOP: Không triển khai P1.7 hoặc P1.8.**