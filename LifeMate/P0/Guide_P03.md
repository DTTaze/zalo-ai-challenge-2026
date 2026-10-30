# TASK — P0.3: Kiểm thử Tool Read/Write

Tiếp tục project LifeMate hiện tại. KHÔNG viết lại project từ đầu.

## Bước 1 — Audit kết quả P0.2

- Kiểm tra `test_05_disk_immutability` có tự đọc file `state.json` hay không.
- Nếu có, sửa hoặc loại bỏ cách kiểm thử truy cập trực tiếp này, ưu tiên API SDK hợp lệ.
- Ghi nhận hai ResourceWarning phát sinh từ SDK.
- Không tự ý sửa SDK chính thức.
- Xác minh tài liệu khảo sát P0.1 đã hoàn chỉnh hay chưa.

## Bước 2 — Triển khai P0.3

1. Đọc danh sách tool và schema thực tế.
2. Chọn một công cụ đọc và một công cụ ghi an toàn từ SDK.
3. Chỉ thực hiện kiểm thử ghi trên môi trường train được phép.
4. Gọi công cụ với tham số hợp lệ.
5. Ghi lại lời gọi thực tế và phản hồi từ SDK.
6. Kiểm tra thay đổi trạng thái qua API được phép.
7. Lấy `state_hash` trước và sau thao tác.
8. Kiểm tra trace chứa đầy đủ lời gọi đã thực thi.
9. Thử một trường hợp truyền tham số sai và ghi nhận lỗi.

## Điều kiện bắt buộc

- Không truy cập trực tiếp `state.json`.
- Không tự tạo API hoặc tool giả.
- Không sử dụng public_test để tạo nhãn huấn luyện.
- Không xây dựng LLM, ASR hoặc P1.
- Phân biệt rõ test PASS, FAIL và BLOCKED.

## Output

Tạo hoặc cập nhật:
- `tests/test_tool_read_write.py`
- `docs/p0_test_report.md`

Chạy test thực tế, ghi log, giải thích từng kết quả và kết luận có đủ điều kiện chuyển sang P0.4 hay không.

DỪNG sau khi hoàn thành P0.3.