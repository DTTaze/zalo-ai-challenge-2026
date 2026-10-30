# Các ràng buộc kỹ thuật của SDK `zaic_tools` (SDK Constraints)

> **Mục đích:** Ghi nhận toàn bộ các quy tắc, hạn chế, điều kiện biên và hành vi runtime đã được kiểm chứng trực tiếp từ mã nguồn SDK `zaic_tools`.

---

## 1. Ràng buộc về Môi trường và Quyền truy cập
- **Tuyệt đối không truy cập file hệ thống trực tiếp:**
  File `state.json` nằm trong `<split>_environment/<id>/state.json` chỉ được nạp qua `ToolEnv(split, id, root=...)`. Agent không được mở trực tiếp file này để đọc hay gán nhãn.
- **Tính bất biến trên ổ đĩa:**
  Khi `ToolEnv` thực thi các tool ghi (ví dụ `calendar.update_event`, `sms.send`), mọi thay đổi đều diễn ra hoàn toàn trên đối tượng `Session.states` trong RAM. File gốc trên đĩa không bị thay đổi.
- **Ràng buộc Single Session:**
  Mỗi mẫu dự đoán chỉ được tạo **duy nhất một lần** một `ToolEnv`. Mọi lời gọi `env.call(...)` phát sinh trên session đó đều được tích lũy vào `env.get_tool_calls()`.

---

## 2. Ràng buộc về Lời gọi công cụ và Phản hồi
- **Danh sách cho phép (Allowed Tools):**
  Trong mỗi mẫu, `env.allowed` được giới hạn nghiêm ngặt bởi danh sách các app và tool được liệt kê trong `sample["context"]["installed_apps"]`, cộng thêm duy nhất một tool hệ thống là `sys.ask_missing_info`.
- **Cơ chế từ chối (Rejection):**
  Một lời gọi `env.call(name, arguments)` chỉ bị từ chối (`{"ok": False, "error": "..."}`) khi:
  1. Tool không tồn tại trong catalog hoặc không thuộc danh sách `installed_apps` của mẫu.
  2. Thiếu tham số bắt buộc (`required`).
  3. Giá trị tham số vi phạm kiểu dữ liệu, enum, khoảng giá trị hoặc cấu trúc schema.
  4. Vi phạm ràng buộc `x-one-of` (ví dụ: bắt buộc phải có `contact_id` hoặc `phone_number`).
- **Xử lý ngoại lệ an toàn:**
  Nếu một tham số hợp lệ về mặt schema nhưng logic thực tế không tìm thấy (ví dụ ID liên hệ không tồn tại, số dư không đủ), tool vẫn trả về `{"ok": True, "done": False, "message": "..."}` hoặc danh sách rỗng. SDK không ném Exception làm dừng pipeline.
- **Xử lý `env.validate()` vs `env.call()`:**
  - `env.validate()`: Chỉ kiểm tra schema, **không lưu lại vết** trong danh sách tool calls.
  - `env.call()`: Thực thi logic và **luôn lưu lại vết** (kể cả khi call bị từ chối).

---

## 3. Ràng buộc về Trạng thái và `state_hash`
- **Các App thời gian thực (`LIVE_APPS`):**
  `exchange_rate`, `fuel_price`, `gold_price`, `lottery`, `weather` là các app thông tin thời gian thực. Trạng thái của các app này **bị loại bỏ hoàn toàn** khi chuẩn hóa (`canon(state)`), do đó không ảnh hưởng tới `state_hash`.
- **Trường văn bản tự do (`FREE_TEXT_KEYS`):**
  `address`, `body`, `content`, `dropoff`, `expression`, `label`, `location`, `name`, `note`, `pickup`, `subject`, `title`. Toàn bộ các trường này bị loại bỏ khỏi `canon(state)` trước khi băm sha256. Do đó, việc thay đổi nội dung văn bản tự do chỉ được ban tổ chức chấm bằng Token-F1 trên arguments của tool call, không làm lệch `state_hash`.
- **Tính toàn vẹn Replay:**
  Điểm số mẫu bằng 0 nếu $\mathrm{hash}_{\mathrm{sys}} \neq \mathrm{hash}_{\mathrm{gold}}$. Do đó, chuỗi hành động phải tái lập chính xác trạng thái trong bộ nhớ.

