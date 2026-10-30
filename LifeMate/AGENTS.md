# AGENTS.md — Quy tắc làm việc cho AI Coding Agent trong LifeMate

Tài liệu này là **bắt buộc** áp dụng cho mọi AI Coding Agent khi tham gia phát triển dự án LifeMate.

---

## 1. Nguyên tắc cốt lõi (Core Principles)

1. **Tuân thủ ranh giới module (Module Boundary Enforcement):**
   - Chỉ thao tác trong module của giai đoạn đang làm việc (`P0/`, `P1/`, `P2/`, `P3/`).
   - Tuyệt đối **không tự ý sửa đổi code** của các module đã hoàn thiện hoặc module khác khi chưa có yêu cầu trực tiếp từ Tech Lead / User.
   - Khi cần dùng logic chung, hãy dùng thư mục `shared/`. Không được copy/paste nhân bản logic.

2. **Quy tắc đọc tài liệu (Documentation-First):**
   - Trước khi bắt đầu làm bất kỳ task nào, AI **chỉ đọc**:
     - `AGENTS.md`
     - `docs/ARCHITECTURE.md`
     - Báo cáo bàn giao liên quan: ví dụ `docs/P0_HANDOFF.md`, `docs/TOOL_GATEWAY_CONTRACT.md`.
     - File README của module đang làm (ví dụ `P1/README.md`).
   - Tuyệt đối **không quét hàng loạt thư mục data** (`P0/Data/...`) để tránh gây tràn context và lãng phí token.

3. **Bảo toàn tính toàn vẹn trạng thái (State Integrity):**
   - **Cấm truy cập/sửa trực tiếp** các file `state.json` trong `train_environment` hoặc `public_test_environment`.
   - Mọi tương tác thay đổi trạng thái môi trường **bắt buộc phải đi qua ToolEnv hoặc ToolGateway Contract** (`shared/tool_gateway.py`).

4. **Kỷ luật SDK và Dữ liệu:**
   - Không copy bộ thư viện `zaic_tools` sang các folder khác.
   - Sử dụng `shared.env_config.setup_zaic_sdk()` để trỏ import đường dẫn SDK gốc.

5. **Phạm vi triển khai (Scope Control):**
   - Không làm trước các chức năng thuộc giai đoạn tương lai (ví dụ: đang làm P1 thì không cài đặt whisper ASR của P3, không can thiệp prompt context của P2).
   - Mọi thay đổi đối với `shared/` hoặc `P0/` phải được giải trình rõ tác động và xin xác nhận.

6. **Kiểm thử hồi quy (Regression Testing):**
   - Trước khi kết thúc một nhiệm vụ, phải chạy lại toàn bộ test suite liên quan (`python -m pytest P0/tests`, v.v.) để đảm bảo không làm gãy các tính năng đã pass trước đó.

