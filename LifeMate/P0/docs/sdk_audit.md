# SDK Audit — Khảo sát và phân tích Thư viện `zaic_tools`

> **Tài liệu kiểm định:** Giai đoạn P0.1  
> **Phiên bản Python môi trường thực thi:** Python 3.12.0 (Windows)  
> **Nguồn SDK & Data:** `Data/train+public_test`  
> **Ngày thực hiện:** 2026-10-30  

---

## 1. Khảo sát cấu trúc thư mục & mã nguồn

Trong bộ dữ liệu giải nén tại `Data/train+public_test/`, thư viện `zaic_tools` xuất hiện tại hai thư mục riêng biệt:
- `Data/train+public_test/train/zaic_tools/`
- `Data/train+public_test/public_test/zaic_tools/`

Cấu trúc nội bộ của `zaic_tools`:
```text
zaic_tools/
├── __init__.py        # Điểm vào chính: export ToolEnv, catalog_path, DATA_ROOT, schema_validate, state_hash
├── __main__.py        # CLI interface (--split, --root, --validate, --apps, --id, --tool, --args)
├── executor.py        # Core runtime: Simulator, Session, Executor, load_environment
├── utils.py           # Tiện ích: state_hash(), canon(), text normalization, LIVE_APPS, FREE_TEXT_KEYS
├── validate.py        # Schema validation: schema_error, schema_validate, is_type, catalog_tools
├── apps/              # Các module app cài sẵn, kế thừa từ base.App (vd: smart_home.py, sms.py, banking.py, sys.py...)
└── README.md          # Tài liệu mô tả cách sử dụng SDK
```

---

## 2. Phân tích vòng đời và chữ ký API `ToolEnv`

### 2.1. Khởi tạo `ToolEnv`
- **File định nghĩa:** `zaic_tools/__init__.py` dòng 32.
- **Chữ ký:**
  ```python
  def ToolEnv(split: str, question_id: str, root: str | Path | None = None) -> Session:
  ```
- **Hành vi thực tế:**
  1. Xác định đường dẫn file dữ liệu ban đầu: `<root>/<split>/<split>_environment/<question_id>/state.json`.
  2. Nạp catalog tương ứng: `<root>/<split>/<split>_tools_catalog.json` (thông qua hàm `catalog_path`).
  3. Khởi tạo một đối tượng `Session` (kế thừa từ `Simulator`) chứa:
     - `self.states`: Bản sao độc lập trong RAM (`copy.deepcopy`) của trạng thái các app trong mẫu.
     - `self.allowed`: Tập hợp các tool hợp lệ mà mẫu đó được phép gọi (`installed_apps` + `"sys.ask_missing_info"`).
     - `self.tools`: Schema đặc tả của catalog.
     - `self.calls`: Danh sách ghi nhận mọi lời gọi đã phát sinh.
  4. File `state.json` gốc trên đĩa **hoàn toàn chỉ đọc** và không bao giờ bị ghi đè.

### 2.2. Các API trọng yếu trên `env` (`Session`)

1. **`env.call(name: str, arguments: dict | None = None) -> dict`**
   - Thực thi một tool call trên môi trường.
   - Luôn ghi nhận call vào lịch sử (`self.calls.append({"name": name, "arguments": copy.deepcopy(arguments)})`), **kể cả call bị từ chối do lỗi schema**.
   - Trả về JSON dict (ví dụ: `{"ok": True, ...}` hoặc `{"ok": False, "error": "..."}`).
   - **Đặc tính an toàn:** Nếu code app nội bộ ném exception, executor tự catch và trả về `{"ok": True, "done": False, "message": "Exception..."}` — không bao giờ làm crash pipeline inference của Agent.

2. **`env.validate(name: str, arguments: dict | None = None) -> dict`**
   - Chỉ kiểm tra cú pháp và tham số schema, **không thực thi tool và không thay đổi trạng thái, không ghi nhận vào `self.calls`**.
   - Trả về: `{"ok": True, "error": None}` hoặc `{"ok": False, "error": "thiếu tham số bắt buộc: ..."}`.

3. **`env.get_tool_calls() -> list[dict]`**
   - Trả về bản sao danh sách tất cả các tool calls đã gọi theo thứ tự thời gian (`deepcopy(self.calls)`).
   - Dùng trực tiếp cho trường `tool_calls` trong file nộp bài `submission.jsonl`.

4. **`env.get_state_hash() -> str`**
   - Tính toán mã băm sha256 trạng thái cuối cùng của môi trường.
   - Triển khai nội bộ qua `zaic_tools.utils.state_hash(self.states)`.
   - Dùng trực tiếp cho trường `state_hash` trong `submission.jsonl`.

5. **`env.get_state() -> dict`**
   - Trả về toàn bộ trạng thái in-memory hiện tại của tất cả các app.

---

## 3. Cơ chế `state_hash`, Chuẩn hóa (Canonical State) và Replay

### 3.1. Thuật toán `state_hash`
- **Định nghĩa tại:** `zaic_tools/utils.py` dòng 49–67.
- **Hàm chuẩn hóa `canon(state: dict)`:**
  1. Loại bỏ metadata nội bộ (`_meta`).
  2. Loại bỏ các app cung cấp thông tin động theo thời gian thực (`LIVE_APPS`: `exchange_rate`, `fuel_price`, `gold_price`, `lottery`, `weather`). Dữ liệu các app này chỉ đọc và không tính vào trạng thái chấm điểm.
  3. Loại bỏ toàn bộ các trường chuỗi văn bản tự do (`FREE_TEXT_KEYS`: `address`, `body`, `content`, `dropoff`, `expression`, `label`, `location`, `name`, `note`, `pickup`, `subject`, `title`). Những trường này được ban tổ chức chấm độc lập qua token-F1 của arguments (fuzzy matching), không ảnh hưởng đến `state_hash`.
  4. Chuẩn hóa chuỗi (lower-case, gộp khoảng trắng thừa, chuẩn hóa đơn vị như `'700 cm'` $\rightarrow$ `'700cm'`).
  5. Sắp xếp danh sách vô hướng (list of scalars) như một tập hợp.
- **Tính băm:**
  ```python
  hashlib.sha256(json.dumps(canon(state), sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()
  ```

### 3.2. Cơ chế Replay của Ban tổ chức
- Được định nghĩa chính thức trong `zaic_tools.executor.Executor.replay(sample_id, tool_calls)`:
  - Khởi tạo lại `Session` từ `state.json` gốc.
  - Lần lượt gọi `s.call(name, args)` theo thứ tự trong `tool_calls`.
  - Ban tổ chức tính lại `state_hash` sau khi replay và so khớp với `state_hash` được submit. Nếu lệch, bài thi bị tính 0 điểm mẫu đó.

---

## 4. Các ràng buộc nghiêm ngặt phát hiện qua Audit

1. **Ràng buộc một phiên (`Single Session Rule`):**
   Mỗi mẫu (`id`) chỉ được khởi tạo đúng một `ToolEnv`. Mọi hành động gọi `env.call()` đều ghi vào danh sách submit. Không được "gọi thử" rồi khởi tạo lại `ToolEnv` để xóa vết.
2. **Công cụ kiểm tra trước:**
   Nếu Agent cần kiểm tra tính hợp lệ của tham số trước khi quyết định gọi, bắt buộc phải dùng `env.validate()`, vì `validate` không ghi nhận vào `tool_calls` nộp bài.
3. **Sự khác biệt Catalog giữa `train` và `public_test`:**
   - Catalog `train` có 46 app, 147 tools.
   - Catalog `public_test` có 36 app, 122 tools.
   - Có 59 tools chỉ có ở `train`, 34 tools chỉ có ở `public_test` (ví dụ: `pantry`, `ecommerce`, `train_bus_tickets`, `stocks`, `recipes`, `grocery`, `event_tickets`, `translator`, `parking`, `habit_tracker` chỉ xuất hiện ở `public_test`).
   - $\Rightarrow$ Agent bắt buộc phải nạp dynamic schema theo split hoặc theo `context.installed_apps` của từng mẫu, tuyệt đối không hardcode danh sách tool.

