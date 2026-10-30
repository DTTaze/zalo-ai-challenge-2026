# ROLE
Bạn là Senior Software Architect chuyên Python, Modular Architecture, AI Agents và AI-assisted Development.

# CONTEXT

Tôi đang xây dựng LifeMate theo từng giai đoạn P0, P1, P2, P3.

P0 hiện có 21 unit/integration tests PASS.

Tôi sử dụng AI Coding Agent để phát triển nên cần kiến trúc dễ bàn giao giữa các giai đoạn, hạn chế AI đọc file thừa, sửa nhầm code đã ổn định hoặc triển khai trùng lặp.

# OBJECTIVE

Tổ chức project thành các module độc lập theo giai đoạn, nhưng có khả năng tích hợp thành một hệ thống duy nhất.

# TASKS

## 1. Audit project

- Đọc cấu trúc hiện tại.
- Xác định code có khả năng tái sử dụng từ P0.
- Xác định các test và tài liệu cần giữ nguyên.
- Phát hiện đường dẫn tuyệt đối hoặc import có thể bị lỗi khi tổ chức lại project.

## 2. Thiết kế modular architecture

Tạo cấu trúc cấp cao:

- `P0/`: kiểm thử và tài liệu SDK.
- `P1/`: Text-to-Tool Agent.
- `P2/`: Vietnamese Context Processing.
- `P3/`: ASR.
- `shared/`: các thành phần dùng chung.
- `integration/`: ghép và kiểm thử pipeline.
- `docs/`: tài liệu kiến trúc và bàn giao.

Không nhân bản SDK hoặc dữ liệu môi trường giữa các module.

## 3. Tạo tài liệu giao tiếp

Tạo:
- `AGENTS.md`: quy tắc làm việc cho AI.
- `docs/ARCHITECTURE.md`: kiến trúc tổng thể.
- `docs/P0_HANDOFF.md`: chức năng, API, test và giới hạn đã xác minh của P0.
- `docs/TOOL_GATEWAY_CONTRACT.md`: interface kết nối P0 với P1.
- `P1/README.md`: phạm vi và mục tiêu P1.1.

Mỗi tài liệu ngắn gọn, tập trung vào thông tin cần thiết.

## 4. Quy định cho AI Coding Agent

Khi xử lý một giai đoạn:

- Chỉ đọc các tài liệu tổng quan và bàn giao trước.
- Chỉ mở source file liên quan khi cần.
- Không quét toàn bộ dữ liệu train/public_test.
- Không truy cập trực tiếp state.json.
- Không tự ý sửa các module khác.
- Không triển khai chức năng của giai đoạn chưa được yêu cầu.
- Không tạo bản sao của logic đã có trong shared.
- Phải tái sử dụng các interface hiện có.

Nếu cần thay đổi shared hoặc P0, phải giải thích tác động và chỉ thực hiện khi được phê duyệt.

## 5. Regression testing

- Chạy lại toàn bộ 21 test P0.
- Kiểm tra import và đường dẫn.
- Kiểm tra phần code dùng chung vẫn hoạt động.
- Báo cáo PASS/FAIL và bằng chứng thực tế.

# STOP CONDITION

Chỉ tổ chức lại kiến trúc, tạo tài liệu và kiểm tra khả năng tái sử dụng.

KHÔNG xây dựng LLM Agent P1 trong nhiệm vụ này.

Báo cáo những thay đổi đã thực hiện và các điểm còn cần quyết định.