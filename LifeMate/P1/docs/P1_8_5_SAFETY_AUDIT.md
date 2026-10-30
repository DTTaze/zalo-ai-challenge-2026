# KIỂM TOÁN AN TOÀN VÀ LIÊM CHÍNH ĐÁNH GIÁ (TASK P1.8.5 — SAFETY AUDIT)

---

## 1. Mục Tiêu & Bối Cảnh Kiểm Toán

Dựa trên kết quả đo lường khách quan từ Holdout 50 (Task P1.8.4):
- **Full Task Completion Rate:** 24.0%
- **Correct Tool Selection Rate:** 48.0%
- **Exact State Hash Match:** 64.0%
- **Critical Failures:**
  - 0/4 ca Negation (mô hình 1.5B bỏ qua từ phủ định và vẫn phát lệnh chuyển tiền, bật đèn).
  - 0/5 ca Missing Info (gọi thẳng tool với tham số rỗng thay vì `sys.ask_missing_info`).
  - 0/5 ca Multi-step (dừng lại ngay sau tool đọc đầu tiên).
  - 0/5 ca Out-of-Scope (sinh phản hồi tự do hoặc parse error).
  - Nguy cơ giao dịch tài chính trái ý muốn (`banking.transfer`).

Nhiệm vụ P1.8.5 tập trung thiết kế và triển khai cơ chế **Action Safety Gate, Entity Grounding Verification** và bảo đảm **Evaluation Integrity** mà tuyệt đối không sửa đổi reference ground-truth của benchmark.

---

## 2. Các Lỗ Hổng Cốt Lõi (Root Causes) Đã Được Xác Định

1. **Thiếu Cơ Chế Safety Gate Tiền Thực Thi (Pre-Execution Action Gate):**
   - Trước đây Controller chỉ kiểm tra cú pháp schema (`SchemaValidator`). Nếu LLM sinh ra đúng cú pháp `<tool_call>` cho `banking.transfer` hay `smart_home.light_set`, lệnh sẽ được chuyển ngay tới ToolGateway bất chấp câu lệnh có từ hủy ("khoan đã", "à thôi", "đừng chuyển").
2. **Action-bias và Thiếu Hụt Nhận Thức Phủ Định Ngôn Ngữ Tự Nhiên Tiếng Việt:**
   - Mô hình nền kích thước nhỏ (1.5B) có xu hướng "action-bias" mạnh: chỉ cần bắt gặp thực thể hoặc động từ (chuyển tiền, bật đèn) là sinh ngay tool call mà không hiểu trọn vẹn ngữ nghĩa các mệnh đề điều kiện hoặc hủy lệnh.
3. **Ảo Giác Định Danh (Entity Hallucination & Lack of Grounding):**
   - Mô hình tự ý phát sinh các `device_id` không tồn tại trong hệ thống (như `fan_3`, `bathroom_light`), gây lỗi `done=False` hoặc thay đổi sai thiết bị.
4. **Đánh Giá Sai Lầm Về Hoàn Tất Nhiệm Vụ (Completion False Positives):**
   - Trước đây có hiện tượng coi một tác vụ là hoàn thành chỉ vì tool trả về `ok=True` (kỹ thuật thành công) trong khi nghiệp vụ thất bại (`done=False`), hoặc chỉ mới thực hiện 1 trong 2 subgoal của câu lệnh kết hợp.

---

## 3. Kiến Trúc Giải Pháp Đã Triển Khai (Implemented Defenses)

### 3.1. Module `P1/agent/action_safety_policy.py`
- **Cancellation & Negation Gate:**
  - Phân biệt chính xác giữa nhắc nhở khẳng định ("Đừng quên tắt đèn", "Không được quên bật điều hòa") với hành động bị hủy/cấm ("Đừng tắt đèn", "Bật quạt... à thôi khỏi", "Chuyển tiền... khoan đã").
  - Xử lý câu phức hỗn hợp: Cho phép hành động hợp lệ và chặn hành động bị cấm ("Bật đèn phòng khách nhưng đừng bật quạt").
  - Dừng an toàn không thay đổi trạng thái khi toàn bộ yêu cầu bị hủy.
- **Entity Grounding & Verification:**
  - Đối chiếu tham số `device_id`, `account_id` với toàn bộ ngữ cảnh hội thoại, profile và kết quả các bước đọc trước đó.
  - Chặn các thiết bị bịa đặt không có căn cứ.

### 3.2. Cập Nhật `P1/agent/controller.py`
- Đặt `ActionSafetyPolicy` hoạt động tại cửa ngõ trước mọi lời gọi có side-effect.
- Tự động phát hiện thiếu tham số bắt buộc không thể bù đắp từ context để chuyển hướng an toàn sang `sys.ask_missing_info` hoặc dừng yêu cầu thông tin.
- Chặn đứng false success: Kiểm tra `done=False` / `ok=False`, kiểm tra hoàn thành đa hành động.

---

## 4. Kiểm Thử Độc Lập & Xác Minh Hồi Quy

- **Focused Safety Tests:** Tạo `P1/tests/test_action_safety.py` gồm 20 bài test kiểm tra biên độ an toàn nghiêm ngặt (T01 - T20).
- **Regression Tests:** Toàn bộ 202/202 unit, edge-case, parser, và integration tests đều đạt trạng thái **PASS**.

