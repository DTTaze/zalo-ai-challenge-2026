# P0 Handoff Document — Bàn giao Giai đoạn P0

## 1. Trạng thái hiện tại
- **21/21 Unit/Integration Tests PASS** hoàn toàn trong thư mục `P0/tests/`.
- SDK `zaic_tools` hoạt động ổn định trên cả hai tập `train` và `public_test`.

---

## 2. Các chức năng và API cốt lõi đã xác minh

Lớp `ToolEnv` trong `zaic_tools`:
```python
from shared.env_config import setup_zaic_sdk, DATA_DIR
setup_zaic_sdk("train")
from zaic_tools import ToolEnv

env = ToolEnv(split="train", sample_id="train_0001", root=DATA_DIR)
```

### Các phương thức chính:
1. `env.call(tool_name: str, parameters: dict) -> dict`:
   - Thực thi tool ghi hoặc đọc.
   - Trả về dictionary:
     - `ok`: boolean (True nếu thành công, False nếu thất bại).
     - `error`: chuỗi thông báo lỗi cụ thể khi `ok=False`.
     - Các trường dữ liệu tương ứng theo schema trả về của tool.
2. `env.get_tool_calls() -> list[dict]`:
   - Lấy toàn bộ trace các lệnh tool đã chạy thành công trong phiên làm việc.
3. `env.get_state_hash() -> str`:
   - Trả về chuỗi mã băm SHA256 (64 ký tự hex) đại diện cho toàn bộ trạng thái hiện hành.
4. `env.get_state() -> dict`:
   - Trả về bản sao trạng thái nội bộ (đã loại bỏ metadata `_meta`).

---

## 3. Danh mục công cụ (Tool Catalog)
- Đã tổng hợp 181 tools thực tế tại `P0/docs/tool_catalog.md`.
- File schema gốc:
  - `Data/train+public_test/train/train_tools_catalog.json`
  - `Data/train+public_test/public_test/public_test_tools_catalog.json`
- Phân loại rõ ràng:
  - Tool đọc: an toàn, không làm thay đổi `state_hash` (vd: `calendar.list_events`, `weather.get_forecast`).
  - Tool ghi: thay đổi trạng thái, làm biến đổi `state_hash` (vd: `calendar.update_event`, `smart_home.light_set`).

---

## 4. Các đặc tính và giới hạn quan trọng đã xác minh (Caveats & Limits)
1. **Kiểm tra schema nghiêm ngặt:** Nếu truyền thiếu tham số bắt buộc hoặc sai kiểu dữ liệu (vd: truyền `int` cho trường `str`), SDK sẽ trả về `ok: False` và giữ nguyên trạng thái.
2. **Khả năng Replay xác định (Deterministic Replay):** Thực hiện lại đúng danh sách `get_tool_calls()` trên một instance `ToolEnv` mới sẽ tạo ra `state_hash` giống hệt 100%.
3. **Độc lập phiên làm việc:** Mỗi instance `ToolEnv` là hoàn toàn độc lập trong bộ nhớ.
4. **Không can thiệp trực tiếp file state:** Tránh chỉnh sửa trực tiếp `state.json` vì sẽ làm sai lệch cơ chế hash và schema nội bộ.

---

## 5. Danh sách 21 Unit/Integration Tests
1. `test_robustness.py`: 7 tests kiểm tra thiếu tham số, sai type, sai enum, tool không tồn tại, tính bất biến khi lỗi, tính độc lập instance.
2. `test_sdk_integration.py`: 1 test End-to-End đầy đủ vòng đời đọc -> tính toán -> ghi -> replay xác thực hash.
3. `test_sdk_smoke.py`: 5 tests kiểm tra vòng đời train/public_test, tool đọc, tool ghi, cô lập state.
4. `test_state_replay.py`: 4 tests kiểm tra replay nhiều bước, tính xác định hash, cô lập nhiều instance.
5. `test_tool_read_write.py`: 4 tests phân loại tool đọc, tool ghi, tính luỹ đẳng của tool đọc.

