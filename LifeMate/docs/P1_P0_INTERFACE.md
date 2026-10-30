# docs/P1_P0_INTERFACE.md — Đặc tả Interface thực tế giữa P0 và P1

Tài liệu này tổng hợp chữ ký API, cấu trúc thực tế của `zaic_tools.ToolEnv` từ P0 và giao ước tương tác (contract) cho P1.

---

## 1. Nguồn gốc và môi trường P0

- **SDK Location:** `Data/train+public_test/train` hoặc `Data/train+public_test/public_test`
- **Helper nạp SDK:** `shared.env_config.setup_zaic_sdk(split)`
- **Data Root:** `shared.env_config.DATA_DIR` (`Data/train+public_test`)
- **Nguyên tắc an toàn:**
  - Không truy cập trực tiếp file `state.json` trong `<split>_environment/`.
  - Mọi thao tác bắt buộc qua `ToolEnv` hoặc Gateway bọc quanh nó.
  - Mỗi mẫu (sample) khởi tạo chính xác 1 `ToolEnv`.

---

## 2. Interface thực tế của `zaic_tools.ToolEnv`

### Khởi tạo
```python
from shared.env_config import DATA_DIR, setup_zaic_sdk
setup_zaic_sdk("train")  # hoặc "public_test"
from zaic_tools import ToolEnv

env = ToolEnv(split="train", sample_id="train_0001", root=DATA_DIR)
```

### Thuộc tính của instance `ToolEnv`:
- `env.sample_id` (`str`): ID mẫu (vd: `"train_0001"`).
- `env.kind` (`str`): Tên split (`"train"` hoặc `"public_test"`).
- `env.apps` (`dict[str, App]`): Dictionary các ứng dụng được nạp trong phiên.
- `env.tools` (`dict[str, dict]`): Toàn bộ tool schemas có sẵn trong môi trường. Key là `tool_name` (vd: `"calendar.create_event"`), value là dict JSON Schema định nghĩa parameters/required/type/description.
- `env.allowed` (`set[str]`): Tập hợp các tool names được phép gọi trong sample cụ thể này.
- `env.calls` (`list[dict]`): Danh sách các tool calls đã ghi nhận (tương đương với dữ liệu trả về của `get_tool_calls()`).
- `env.now` (`datetime` hoặc `str`): Mốc thời gian hệ thống của sample.

### Phương thức của instance `ToolEnv`:
1. `env.call(name: str, parameters: dict[str, Any]) -> dict[str, Any]`
   - Thực thi tool đọc hoặc ghi.
   - Trả về: `{"ok": bool, "error": str, ...}`.
   - Cả tool thành công lẫn tool thất bại (khi gọi `env.call`) đều được ghi nhận vào trace `env.calls`.
2. `env.validate(name: str, parameters: dict[str, Any]) -> dict[str, Any]`
   - Xác thực cú pháp và schema mà **không thực thi** và **không ghi vào trace calls**.
   - Trả về: `{"ok": True}` hoặc `{"ok": False, "error": "chi tiết lỗi"}`.
3. `env.get_tool_calls() -> list[dict[str, Any]]`
   - Trả về danh sách copy của các lời gọi tool đã thực thi trong session:
     ```python
     [
         {"name": "calendar.list_events", "arguments": {}},
         {"name": "smart_home.light_set", "arguments": {"device_id": "light_01", "state": "on"}}
     ]
     ```
4. `env.get_state_hash() -> str`
   - Trả về chuỗi SHA256 hex (64 ký tự) của trạng thái hiện tại.
5. `env.get_state() -> dict[str, Any]`
   - Trả về bản sao trạng thái toàn bộ ứng dụng (đã lọc bỏ metadata `_meta`).
6. `env.close()`:
   - **Lưu ý:** `ToolEnv` **không có** method `close()` vì trạng thái hoàn toàn nằm trên RAM (in-memory) và không giữ socket/file descriptor mở.

---

## 3. Interface Gateway Contract (`shared/tool_gateway.py`)

`ToolGatewayProtocol` định nghĩa:
```python
from typing import Any, Dict, List, Protocol

class ToolGatewayProtocol(Protocol):
    def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Thực thi tool và trả về kết quả có 'ok' (bool) và 'error' (nếu có)."""
        ...

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        """Lấy trace các tool calls đã thực thi."""
        ...

    def get_state_hash(self) -> str:
        """Lấy state hash hex 64 ký tự."""
        ...
```

### Khả năng mở rộng cho Gateway ở P1.1:
Gateway bọc `ToolEnv` thực tế (`ZAICGateway`) sẽ map:
- `call_tool(tool_name, parameters)` -> gọi `env.call(name=tool_name, parameters=parameters)`
- `get_tool_calls()` -> gọi `env.get_tool_calls()`
- `get_state_hash()` -> gọi `env.get_state_hash()`
- Cung cấp thêm `get_allowed_tools()` / `get_tool_schemas()` dựa trên `env.allowed` và `env.tools` để P1 Agent biết được các tool hợp lệ mà không cần truy cập biến nội bộ.
- Cung cấp thêm `validate_tool(tool_name, parameters)` sử dụng `env.validate` nếu cần kiểm tra trước khi gọi.

---

## 4. Các điểm rủi ro & Lưu ý kỹ thuật cho P1

1. **Khác biệt tên tham số `env.call`:**
   - Trong `ToolEnv.call(name, parameters)`, tham số là `name`.
   - Trong `ToolGatewayProtocol.call_tool(tool_name, parameters)`, tham số là `tool_name`.
   - Adapter P1.1 sẽ đảm bảo mapping chuẩn xác giữa hai bên.
2. **Deterministic State:**
   - Chỉ các tool ghi mới làm thay đổi `state_hash`. Tool đọc giữ nguyên `state_hash`.
3. **Trace Submission:**
   - Mọi lời gọi qua `env.call` (kể cả trả về `ok: False`) đều nằm trong `get_tool_calls()`. Không được tự ý cắt lọc nếu đã thực sự gửi tới env.

