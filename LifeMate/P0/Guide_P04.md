# TASK — P0.4: State Hash & Replay Verification

Tiếp tục project LifeMate hiện tại, không viết lại các module đã hoàn thành.

## CONTEXT

Hiện tại P0.2 và P0.3 đã chạy 9/9 unit tests thành công. SDK vẫn phát sinh ResourceWarning ở bước khởi tạo.

## OBJECTIVE

Xác minh rằng các tool calls tạo trạng thái cuối có thể tái lập bằng cơ chế replay hợp lệ của zaic_tools.

## TASKS

1. Đọc tài liệu chính thức để xác định cơ chế replay và API state_hash.
2. Kiểm tra các test của P0.3 thực sự xác minh giá trị cập nhật, không chỉ kiểm tra tool không báo lỗi.
3. Tạo một test thực thi các tool calls trên trạng thái đầu hợp lệ.
4. Lấy toàn bộ trace thực tế bằng API SDK.
5. Lấy state_hash cuối cùng bằng API chính thức.
6. Replay trace trên một môi trường khởi tạo tương đương, tuân thủ quy định một ToolEnv cho mỗi lần xử lý mẫu.
7. So sánh hash và xác minh trạng thái qua API hợp lệ.
8. Thử nhiều tool calls liên tiếp và kiểm tra thứ tự thực thi.
9. Kiểm tra replay không bỏ sót, thêm hoặc thay đổi lời gọi.
10. Kiểm tra các thao tác không hợp lệ không gây thay đổi trạng thái ngoài dự kiến.

## CONSTRAINTS

- Không đọc trực tiếp state.json.
- Không sửa SDK của ban tổ chức.
- Không giả định API replay nếu chưa xác minh.
- Không thực hiện replay bằng cách truy cập trạng thái nội bộ trái quy định.
- Không tạo mock và báo PASS thay cho integration test thật.
- Không huấn luyện bằng public_test.
- Không xây dựng LLM hoặc ASR.

## DELIVERABLES

- tests/test_state_replay.py
- docs/p0_replay_report.md

Báo cáo:
- Test name
- PASS / FAIL / BLOCKED
- Hash thực tế hoặc biểu diễn đã được che bớt nếu cần
- Trace và số lượng lời gọi
- Cách xác minh trạng thái cuối
- Nguyên nhân nếu hai lần chạy khác nhau

Chạy lại toàn bộ test suite để kiểm tra regression.

DỪNG sau P0.4 và đưa ra đánh giá có đủ điều kiện chuyển sang P0.5 hay không.