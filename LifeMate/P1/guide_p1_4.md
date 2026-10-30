# TASK P1.4 — Action Parser + JSON Schema Validator

## ROLE
Bạn là Senior Python Engineer chuyên xây dựng AI Agent, LLM Function Calling, JSON Schema Validation và hệ thống an toàn thực thi công cụ.

## CONTEXT

LifeMate đã hoàn thành P0, P1.0, P1.1, P1.2 và P1.3.

Theo báo cáo:
- P1 tests: 33/33 PASS.
- P0 regression: 21/21 PASS.
- Integration: 1/1 PASS.
- Model GPU đã thử: Qwen2.5-1.5B-Instruct.
- Raw output của model sử dụng `<tool_call>...</tool_call>` chứa JSON.

Các vấn đề còn tồn tại:
1. Missing info đôi khi chỉ sinh văn bản thay vì `sys.ask_missing_info`.
2. Thời gian tương đối có nguy cơ sai nếu không sử dụng đúng context.
3. Device ID có thể bị LLM tự suy đoán.

## OBJECTIVE

Tạo Action Parser và Schema Validator để chuyển raw model output thành quyết định có cấu trúc, đảm bảo không có lời gọi tool sai cú pháp hoặc schema được chuyển tới Gateway.

Chỉ thực hiện P1.4.

## 1. Audit existing implementation

Đọc source P0, P1, shared, checklist và tài liệu cuộc thi.

Xác định:
- Format thực tế của Qwen function calling.
- Contract của LLMBackendProtocol.
- Tool schemas thực tế từ P0.
- Contract với Gateway.
- Cách hệ thống biểu diễn CALL, FINISH và lỗi validation.

Không tự phát minh hoặc hardcode tên tool chỉ để vượt qua test.

## 2. Implement ActionParser

Tạo `P1/agent/action_parser.py` hoặc đường dẫn tương ứng với cấu trúc dự án hiện tại.

Yêu cầu:

- Hỗ trợ `<tool_call>` chứa JSON hợp lệ.
- Dùng JSON parser chuẩn, không sử dụng `eval()` hoặc `exec()`.
- Không dựa duy nhất vào regex tham lam để trích xuất JSON.
- Xử lý nested objects, arrays, Unicode tiếng Việt và escaped strings.
- Phân biệt CALL, FINISH, MALFORMED_OUTPUT và UNSTRUCTURED_TEXT.
- Không tự suy ra CALL từ văn bản thường.
- Không âm thầm chuyển mọi phản hồi văn bản thành FINISH.
- Phát hiện nhiều tool calls và xử lý theo contract thống nhất với P1.3. Nếu mỗi vòng chỉ cho phép một hành động, phải báo lỗi rõ ràng khi model trả nhiều hành động.
- Trả về typed result hoặc structured error.

Không thực thi tool trong parser.

## 3. Implement SchemaValidator

Tạo `P1/agent/schema_validator.py`.

Yêu cầu:

1. Nhận parsed action và danh sách allowed tools từ sample hiện tại.
2. Đối chiếu tool name chính xác.
3. Validate arguments theo JSON Schema thực:
   - Required fields.
   - Data types.
   - Enum.
   - Nested objects và arrays.
   - Constraints khác khi schema khai báo.
   - Additional properties theo quy định schema.
4. Không tự ép string sang number, tự đổi ID hoặc thêm tham số còn thiếu.
5. Không sửa thông tin danh tính, địa chỉ, số tiền hoặc tài khoản.
6. Xác nhận `sys.ask_missing_info` theo schema thực khi tool được phép sử dụng.
7. Không tự tạo `sys.ask_missing_info` từ lời từ chối hoặc câu hỏi văn bản.
8. Không tự suy diễn ngày hoặc thiết bị đúng; kiểm tra ngữ nghĩa phụ thuộc context ở bước controller/policy sau này.
9. Khi không hợp lệ, trả ValidationError có mã lỗi, field và lý do rõ ràng.

Chỉ validate. Không gọi ToolGateway, ToolEnv hoặc thay đổi app state.

## 4. Unit tests bắt buộc

Tạo `P1/tests/test_parser_validator.py`.

| ID | Test | Expected |
|---|---|---|
| T01 | XML tool_call hợp lệ | PASS |
| T02 | JSON arguments lồng nhau | PASS |
| T03 | Unicode tiếng Việt | PASS |
| T04 | JSON không hợp lệ | REJECT |
| T05 | Thiếu/malformed XML tag | REJECT |
| T06 | Tool không có trong allowed_tools | REJECT |
| T07 | Thiếu required field | REJECT |
| T08 | Sai kiểu dữ liệu | REJECT |
| T09 | Sai enum | REJECT |
| T10 | Tham số thừa bị schema cấm | REJECT |
| T11 | Tool call hợp lệ giữ nguyên giá trị | PASS |
| T12 | `sys.ask_missing_info` đúng schema | PASS |
| T13 | `sys.ask_missing_info` sai schema | REJECT |
| T14 | Văn bản hỏi lại thay vì tool call | UNSTRUCTURED_TEXT |
| T15 | Kết quả FINISH hợp lệ | PASS |
| T16 | Nhiều tool calls hoặc mixed prose | Theo grammar đã công bố |
| T17 | Tool arguments có prompt injection | Không được thực thi như code |
| T18 | Đầu vào invalid | Không gọi Gateway |

Dùng thêm fuzz/property-based tests nếu phù hợp.

## 5. Regression tests

Chạy:

```powershell
python -m pytest P1/tests/test_parser_validator.py -v
python -m pytest P1/tests -v
python -m pytest integration/test_p0_p1.py -v
python -m pytest P0/tests -v
```

## 6. Kiểm thử với model thật

Sử dụng raw outputs đã lưu từ P1.3 làm fixtures.

Bổ sung ít nhất các tình huống:
- Bật đèn với đúng tool schema.
- Tool không tồn tại.
- Missing info trả về text.
- Missing info trả về structured tool call.
- Tool name hợp lệ nhưng arguments sai.
- Date đúng cấu trúc nhưng sai ngữ nghĩa so với context.

Phân biệt rõ lỗi schema mà P1.4 có thể chặn và lỗi ngữ nghĩa cần xử lý ở P1.5–P1.6.

## 7. Acceptance Criteria

- Parser hoạt động với format model đã kiểm thử.
- Schema Validator dùng schema thực của P0.
- Tất cả negative fixtures bị từ chối đúng.
- Không sinh thêm hoặc chỉnh sửa tool calls tùy tiện.
- Không gọi ToolEnv trong P1.4.
- Không regression P0, P1.0–P1.3.
- Có test đầy đủ và logs thực tế.

## 8. Báo cáo cuối

Xuất bảng:
- Files created/modified.
- Test cases PASS/FAIL/BLOCKED.
- Ví dụ raw output → parsed action → validation result.
- Regression results.
- Rủi ro chưa giải quyết.
- READY/NOT READY FOR P1.5.

**STOP: Không triển khai P1.5 hoặc P1.6.**