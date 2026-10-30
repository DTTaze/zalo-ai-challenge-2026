ROLE: Senior Python Engineer chuyên AI Agent và Integration Testing.

TASK: P1.1 — Gateway Adapter nối P1 với P0.

BỐI CẢNH:
- P1.0 hoàn thành: 2/2 P1 tests PASS, 21/21 P0 regression PASS (theo báo cáo).
- Đã có P1_P0_INTERFACE.md và ToolGatewayProtocol.
- Phát hiện env.call dùng tham số name, protocol dùng tool_name.
- P0 đã hoàn thiện. Bảo vệ P0, không sửa trừ khi thực sự bắt buộc và được giải thích.

YÊU CẦU:
1. Đọc LifeMate_Competition_Guide(1).md, LifeMate_P1_AI_Coding_Checklist.md, P1_P0_INTERFACE.md, P0 source và ToolGatewayProtocol thực tế.
2. Tạo shared/adapters/zaic_tool_gateway.py, kết nối P1 với P0 qua đúng contract hiện tại.
3. Map chính xác tool_name -> name khi gọi env.call; không thay đổi tên tool trong trace/submission.
4. Hỗ trợ truy xuất schemas, thực thi tool, ghi lại ordered trace và đọc env.get_state_hash() theo API thật; không tự bịa interface.
5. Đảm bảo mỗi sample sử dụng đúng một ToolEnv xuyên suốt nhiều tool calls; hỗ trợ dependency injection để unit test bằng FakeEnv.
6. Không đọc/copy/parse state.json hoặc bất cứ file nào thuộc <split>_environment/. Không gọi network.
7. Mọi lời gọi thực sự tới ToolEnv đều phải xuất hiện trong submission trace, kể cả bị environment từ chối. Nếu bị validator từ chối trước ToolEnv thì không ghi thành executed call.
8. Phân biệt schema validation failure, tool execution error và infrastructure failure; không nuốt exception hoặc tự retry lệnh gây side effect.
9. Adapter không được tự quyết định tool, tạo actions hoặc thay đổi arguments ngoài mapping interface.

FILES:
- shared/adapters/zaic_tool_gateway.py
- P1/tests/test_gateway.py
- integration/test_p0_p1.py
- Có thể bổ sung __init__.py hoặc fixture cần thiết.
- Không sửa hoặc thay thế P0 tests.

TEST CASES BẮT BUỘC:
T01: Adapter đáp ứng contract thật.
T02: Gọi tool hợp lệ và nhận kết quả thực.
T03: Mapping tool_name -> name chính xác.
T04: Tool name không tồn tại xử lý đúng.
T05: Arguments sai schema xử lý đúng.
T06: Exception từ ToolEnv được ghi nhận và báo đúng.
T07: Hai calls giữ đúng thứ tự trong trace.
T08: Nhiều calls trên cùng một ToolEnv.
T09: state_hash lấy trực tiếp từ env.get_state_hash().
T10: Không tạo hoặc ghi thêm tool_calls không được thực thi.
T11: Không duplicate call hoặc retry action có side effect.
T12: Integration P1 -> P0 dùng interface thật, không phụ thuộc fake để chứng minh integration.

CHẠY:
python -m pytest P1/tests/test_gateway.py -v
python -m pytest integration/test_p0_p1.py -v
python -m pytest P0/tests -v
python -m pytest P1/tests -v

ACCEPT:
- Unit tests P1.1 PASS.
- Integration P0 ↔ P1 có ít nhất một real tool call PASS.
- 21/21 regression P0 tiếp tục PASS.
- Không có regression P1.0.
- Một sample = một ToolEnv.
- Trace và state_hash chính xác.
- Không giả lập PASS nếu integration chưa chạy được.

BÁO CÁO CUỐI:
1. Files created/modified
2. Mapping và API đã xác minh
3. Test cases + PASS/FAIL/BLOCKED
4. Lệnh test và kết quả thực tế
5. Những rủi ro còn lại
6. Kết luận READY/NOT READY FOR P1.2

STOP: Chỉ hoàn thành P1.1, tuyệt đối không tự chuyển sang P1.2.