# TASK — P0.5: Robustness Testing & Final P0 Audit

## ROLE
Bạn là Senior Python QA Engineer chuyên SDK Integration, Tool Calling, Deterministic Execution và Automated Testing.

## CONTEXT
Project LifeMate đã hoàn thành các kiểm thử P0.2, P0.3 và P0.4.

Kết quả gần nhất:
- 13/13 tests PASS.
- Đã kiểm thử ToolEnv lifecycle.
- Đã kiểm thử read/write tools.
- Đã kiểm thử schema validation.
- Đã kiểm thử tool trace.
- Đã kiểm thử replay và Executor.replay().
- Đã kiểm thử tính nhạy với thứ tự gọi tool.

## OBJECTIVE
Hoàn thành P0.5 để đánh giá toàn diện SDK và quyết định hệ thống có đủ điều kiện bắt đầu P1 — Text-to-Tool Agent hay chưa.

## TASK 1 — Audit toàn bộ test hiện tại

Đọc tất cả test P0.2–P0.4 và kiểm tra:

1. Assertions có thực sự xác minh hành vi không?
2. Có test nào chỉ kiểm tra không phát sinh exception không?
3. Có so sánh giá trị trạng thái thực tế không?
4. Replay có thực sự độc lập không?
5. Có test nào sử dụng mock nhưng báo là integration test không?
6. Có truy cập trực tiếp state.json hay không?
7. Có tuân thủ quy định một ToolEnv cho mỗi mẫu không?

## TASK 2 — Robustness Tests

Tạo các test kiểm tra:

- Thiếu tham số bắt buộc.
- Sai kiểu dữ liệu.
- Giá trị enum không hợp lệ.
- Tool không tồn tại.
- ID đối tượng không tồn tại.
- Tool ghi không thành công.
- Chuỗi tool calls có phụ thuộc dữ liệu.
- Thực hiện nhiều mẫu độc lập.
- Trace có đầy đủ lời gọi thực tế.
- Replay và state_hash nhất quán.

Chỉ kiểm thử những trường hợp SDK thực sự hỗ trợ. Không giả định mọi lỗi đều phải có cùng cơ chế rollback hoặc cùng dạng phản hồi.

## TASK 3 — End-to-End SDK Test

Tạo một kịch bản không sử dụng LLM:

1. Khởi tạo ToolEnv từ mẫu train hợp lệ.
2. Gọi một tool đọc.
3. Dựa vào dữ liệu thực tế để chọn tham số hợp lệ.
4. Gọi một tool ghi.
5. Đọc lại để xác minh kết quả.
6. Thu thập trace.
7. Lấy state_hash.
8. Replay theo cơ chế SDK hợp lệ.
9. So sánh trạng thái và hash.

Không hardcode kết quả giả để test PASS.

## TASK 4 — Final Audit

Đánh giá:

- SDK compatibility.
- Schema correctness.
- Read/write correctness.
- Tool trace completeness.
- Replay consistency.
- State hash consistency.
- Session isolation.
- Exception handling.
- Determinism.
- Offline compatibility.
- Performance measurement.

Phân loại từng mục thành:
PASS / FAIL / BLOCKED / NOT TESTED.

Không đánh dấu PASS nếu không có bằng chứng.

## CONSTRAINTS

- Không sửa SDK chính thức.
- Không đọc trực tiếp state.json.
- Không dùng public_test để tạo nhãn huấn luyện.
- Không xây dựng LLM hoặc ASR.
- Không tạo API giả.
- Không tự ý chuyển sang P1.
- Không coi việc 100% unit tests PASS là bằng chứng mọi yêu cầu cuộc thi đã được đáp ứng.

## DELIVERABLES

- tests/test_robustness.py
- tests/test_sdk_integration.py
- docs/p0_final_audit.md
- docs/p0_evaluation.md

## FINAL REPORT

Báo cáo phải có:

1. Tổng số test.
2. PASS / FAIL / BLOCKED / NOT TESTED.
3. Các lỗi phát hiện.
4. Các giới hạn chưa được xác minh.
5. Bằng chứng từ lệnh test thực tế.
6. Đánh giá độ tin cậy theo từng nhóm.
7. Các rủi ro khi tích hợp LLM.
8. Kết luận GO / NO-GO cho P1.

Chạy lại toàn bộ test suite.

DỪNG sau khi xuất báo cáo P0.5. Không tự triển khai P1.