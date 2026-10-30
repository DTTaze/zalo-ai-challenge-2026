# TASK P1.5 — AgentController & Multi-step Tool Execution

## ROLE

Bạn là Senior AI Agent Engineer chuyên Python, LLM Tool Calling, State Management, Agent Orchestration và Integration Testing.

## CONTEXT

Dự án LifeMate đã hoàn thành:

- P0: 21/21 tests PASS.
- P1.0–P1.4: 51/51 P1 tests PASS.
- Integration P0 ↔ P1: 1/1 PASS.
- LLM hiện tại: Qwen2.5-1.5B-Instruct (test local trên RTX 2050).
- Parser đọc được `<tool_call>...</tool_call>`.
- SchemaValidator kiểm tra tool catalog, allowed_tools và arguments.

Các thành phần đã có:

- LLMBackendProtocol.
- MockLLMBackend.
- LocalLLMBackend.
- ContextBuilder / PromptBuilder.
- ActionParser.
- SchemaValidator.
- ToolGateway Adapter.

## OBJECTIVE

Xây dựng `AgentController` để kết nối các thành phần P1.0–P1.4 thành một vòng lặp Text-to-Tool đa bước.

**Không viết lại các thành phần đã hoàn thành. Chỉ triển khai P1.5.**

---

## 1. Audit trước khi code

Đọc:

- `LifeMate_Competition_Guide(1).md`
- `LifeMate_P1_AI_Coding_Checklist.md`
- `P1_P0_INTERFACE.md`
- Source code P0, P1 và shared liên quan.

Xác minh chữ ký thực tế của:

- LLMBackendProtocol.
- ContextBuilder / PromptBuilder.
- ActionParser.
- SchemaValidator.
- ToolGatewayProtocol.

Nếu interfaces khác với dự kiến, hãy điều chỉnh lớp tích hợp thay vì tự ý sửa P0.

## 2. Implement AgentController

Tạo:

`P1/agent/controller.py`

Yêu cầu xây dựng `AgentController.run()` nhận:

- User text.
- User context.
- Conversation history.
- Gateway được inject.
- LLM backend được inject.

Tạo vòng lặp xử lý:

1. Build context/messages.
2. Gọi LLM để nhận quyết định tiếp theo.
3. Parse raw output.
4. Validate tool name và arguments.
5. Nếu hợp lệ, gọi tool thông qua Gateway.
6. Đưa kết quả tool vào conversation messages theo đúng chat template.
7. Gọi LLM để quyết định bước tiếp theo.
8. Lặp lại đến FINISH hoặc điều kiện dừng an toàn.

Backend không được trực tiếp gọi Gateway.

## 3. Quy định một hành động mỗi lượt

Mỗi lượt LLM chỉ được chọn một trong:

- `CALL`: gọi đúng một tool.
- `FINISH`: kết thúc.
- `MALFORMED` hoặc `UNSTRUCTURED_TEXT`: chuyển sang cơ chế xử lý lỗi.

Nếu model sinh nhiều tool calls trong cùng một phản hồi và parser hiện tại không hỗ trợ, không được tự ý thực thi một phần.

Phải xử lý kết quả parser một cách tường minh.

## 4. Multi-step dependency

Agent phải hỗ trợ luồng:

User: "Bật đèn phòng khách."

LLM chọn tool đọc trạng thái hoặc danh sách thiết bị nếu cần.

Tool trả về thông tin thiết bị.

LLM sử dụng `device_id` thực tế trong kết quả tool để gọi tool bật đèn.

Tool thực thi thành công.

LLM kết thúc bằng FINISH.

Bắt buộc kiểm thử việc sử dụng kết quả đọc làm đầu vào cho hành động ghi tiếp theo, không hardcode device ID.

Hỗ trợ nhiều hành động ở các lượt liên tiếp.

## 5. Tool result handling

Phân biệt:

- Tool thực thi thành công.
- Tool trả `ok=False`.
- Tool execution exception.
- LLM parse error.
- Schema validation error.
- Runtime/infrastructure error.

Khi tool trả `ok=False`, không được tự động xem là thành công.

Đưa kết quả cần thiết về cho LLM trong message role phù hợp và cho phép quyết định bước tiếp theo nếu còn an toàn.

Không tự động retry lệnh có side effect.

Khi lỗi hạ tầng, dừng an toàn và báo trạng thái thực tế.

## 6. Self-correction có giới hạn

Khi parser hoặc validator từ chối output:

- Không gửi tool call không hợp lệ tới Gateway.
- Đưa lỗi có cấu trúc về LLM để yêu cầu quyết định lại.
- Giới hạn số lần sửa lỗi bằng config.
- Không lặp vô hạn.
- Không tự chuyển văn bản thường thành tool call.
- Không tạo `sys.ask_missing_info` bằng cách tự suy đoán từ văn bản.

Mặc định có thể dùng tối đa 2 lần sửa lỗi liên tiếp; phải cấu hình được.

Nếu không sửa được, dừng với trạng thái lỗi nội bộ rõ ràng.

## 7. Missing Info / Out-of-Scope

Ở P1.5 chỉ tích hợp hành vi tối thiểu:

- Nếu LLM sinh `sys.ask_missing_info` hợp lệ và tool được cấp, thực thi qua Gateway và kết thúc lượt.
- Nếu LLM sinh FINISH mà chưa thực thi tool nào, `tool_calls=[]`.
- Không biến lỗi parser hoặc model refusal thành FINISH thành công.
- Không tự đoán thông tin người nhận, địa chỉ, thiết bị hoặc ngày giờ.

Các chính sách missing-info/out-of-scope chuyên sâu sẽ thực hiện ở P1.6.

## 8. Execution trace và state hash

Bắt buộc:

- Một sample chỉ sử dụng một `ToolEnv`.
- Không tạo lại `ToolEnv` khi chuyển lượt.
- `tool_calls` phải phản ánh toàn bộ lời gọi thực sự gửi tới ToolEnv theo thứ tự, kể cả lời gọi bị từ chối tại môi trường.
- Không đưa những lời gọi bị validator chặn vào executed trace.
- `state_hash` lấy từ `env.get_state_hash()` thông qua Gateway.
- Không tự tính hash.
- Không đọc `state.json` hoặc các file thuộc `<split>_environment/`.
- Không tự tạo lời gọi tool khi LLM chưa quyết định.

Output nội bộ có thể gồm `status`, `error`, `steps`, `latency`.

Khi tạo dữ liệu submission, chỉ xuất các trường do ban tổ chức yêu cầu. Không đưa trường debug vào submission.

## 9. Giới hạn tài nguyên

Thêm config:

- `max_steps`
- `max_invalid_retries`
- `max_output_tokens`
- `max_execution_seconds`

Yêu cầu:

- Giới hạn số vòng lặp.
- Kiểm tra ngân sách thời gian trước mỗi lần inference và tool call.
- Không bắt đầu hành động mới khi không còn đủ thời gian an toàn.
- Phân biệt timeout dự đoán và timeout thực tế.
- Không tuyên bố đáp ứng hard deadline nếu chưa kiểm thử cơ chế ngắt inference.

Mục tiêu cuối của cuộc thi là dưới 30 giây/sample.

## 10. Unit tests bắt buộc

Tạo:

`P1/tests/test_agent_loop.py`

| ID | Tình huống | Kết quả |
|---|---|---|
| T01 | FINISH ngay | Không tool calls |
| T02 | Một CALL rồi FINISH | Trace đúng |
| T03 | Read → Write → FINISH | Đúng thứ tự |
| T04 | Hai write actions | Không thiếu call |
| T05 | Write dùng dữ liệu read | Không hardcode ID |
| T06 | Invalid schema | Không gọi Gateway |
| T07 | Invalid output rồi sửa đúng | Bounded correction |
| T08 | Model luôn trả malformed | Dừng an toàn |
| T09 | Tool trả `ok=False` | Không báo thành công |
| T10 | Tool ném exception | Không retry side effect |
| T11 | LLM lặp action vô hạn | Max steps |
| T12 | Nhiều tool calls cùng sample | Một ToolEnv |
| T13 | Gateway trace | Đúng toàn bộ executed calls |
| T14 | state_hash | Lấy trực tiếp từ Gateway |
| T15 | sys.ask_missing_info hợp lệ | Gọi tool rồi kết thúc |
| T16 | FINISH khi không cần tool | Trả `[]` |
| T17 | Tool result có prompt injection | Giữ vai trò dữ liệu |
| T18 | History/context nhiều lượt | Không mất dữ liệu |
| T19 | Vượt time budget | Dừng an toàn |
| T20 | Model sinh nhiều tool calls cùng lượt | Không thực thi một phần |

Dùng MockLLM và FakeGateway cho unit tests. Không cần tải mô hình thật cho các bài unit tests.

## 11. Integration test thực

Mở rộng hoặc tạo mới:

`integration/test_agent_loop.py`

Cần có ít nhất một kiểm thử tích hợp với P0 thật, không chỉ FakeGateway.

Kiểm tra:

- AgentController → Gateway → ToolEnv.
- Tool call thực tế.
- Trace đầy đủ.
- state_hash hợp lệ.
- Một ToolEnv xuyên suốt sample.

Nếu fixture SDK không hỗ trợ một kịch bản, đánh dấu BLOCKED và giải thích. Không giả lập kết quả của real integration test.

## 12. Chạy test

Từ `D:\Zalo_Code`:

```powershell
python -m pytest P1/tests/test_agent_loop.py -v
python -m pytest P1/tests -v
python -m pytest integration -v
python -m pytest P0/tests -v
```

Bắt buộc giữ 51 P1 tests cũ và 21 P0 tests PASS.

## 13. Acceptance Criteria

P1.5 chỉ được đánh dấu PASS khi:

- Controller chạy nhiều bước.
- LLM có thể sử dụng tool result ở lượt trước.
- Parser và Validator hoạt động trước Gateway.
- Trace phản ánh chính xác những gì thực thi.
- Hash lấy từ cùng một ToolEnv.
- Không tạo vòng lặp vô hạn.
- Không tự retry side-effect action.
- Có integration test với Gateway/P0 thật.
- Tất cả regression tests PASS.

Không đánh đồng MockLLM test với model thật.

## 14. Báo cáo cuối

Xuất bảng:

1. Files created/modified.
2. Controller flow và design decisions.
3. Test cases PASS/FAIL/BLOCKED.
4. Commands và pytest logs.
5. Ví dụ multi-step raw decision → tool result → next decision.
6. Trace thực tế và state_hash.
7. Thời gian xử lý đo được.
8. Model thật: PASS / FAIL / NOT VERIFIED.
9. Remaining risks.
10. READY/NOT READY FOR P1.6.

**STOP: Chỉ hoàn thành P1.5. Không tự triển khai P1.6–P1.8.**